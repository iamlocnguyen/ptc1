import io
import json
from pathlib import Path
from typing import Dict, List, Optional, Set
from PIL import Image
import pytest
from sqlalchemy.exc import IntegrityError

from scripts.seed.sync_restaurant_photos import (
    BlockKind,
    BlockedError,
    CandidatePhoto,
    Deduper,
    DownloadError,
    EXIT_CAPTCHA_BLOCKED,
    EXIT_CONSENT_CIRCUIT_BREAK,
    EXIT_OK,
    PhotoKind,
    RestaurantRow,
    StateStore,
    SyncDeps,
    SyncOptions,
    TooLargeError,
    UploadedAsset,
    classify_image_url,
    detect_block,
    extract_photo_from_page,
    parse_args,
    run_reconcile_orphans,
    run_rollback,
    run_sync,
    source_key,
    upscale_google_photo_url,
)


def _make_png(w: int = 800, h: int = 600, color=(30, 110, 90)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_animated_webp() -> bytes:
    buf = io.BytesIO()
    f1 = Image.new("RGB", (400, 400), color=(255, 0, 0))
    f2 = Image.new("RGB", (400, 400), color=(0, 255, 0))
    f1.save(buf, format="WEBP", save_all=True, append_images=[f2], duration=100, loop=0)
    return buf.getvalue()


class FakeFetcher:
    def __init__(self, plan: Dict[str, object]) -> None:
        self.plan = plan
        self.calls: List[str] = []

    def fetch(self, maps_url: str, *, include_streetview: bool = False) -> Optional[CandidatePhoto]:
        self.calls.append(maps_url)
        val = self.plan[maps_url]
        if isinstance(val, Exception):
            raise val
        if callable(val):
            return val(include_streetview)
        return val  # type: ignore[return-value]


class FakeDownloader:
    def __init__(self, data_by_url: Dict[str, object]) -> None:
        self.data_by_url = data_by_url
        self.calls: List[str] = []

    def download(self, url: str, *, max_bytes: int = 10 * 1024 * 1024) -> bytes:
        self.calls.append(url)
        val = self.data_by_url[url]
        if isinstance(val, Exception):
            raise val
        return val  # type: ignore[return-value]


class FakeStore:
    def __init__(self, managed: Optional[List[str]] = None) -> None:
        self.uploaded: List[str] = []
        self.destroyed: List[str] = []
        self.managed = list(managed or [])

    def upload(self, webp_bytes: bytes, *, public_id: str) -> UploadedAsset:
        self.uploaded.append(public_id)
        return UploadedAsset(
            public_id=public_id,
            url=f"https://res.cloudinary.com/demo/image/upload/v1/{public_id}.webp",
        )

    def destroy(self, public_id: str) -> None:
        self.destroyed.append(public_id)

    def list_managed_assets(self, prefix: str = "ptc1/restaurants/") -> List[str]:
        return list(self.managed)


class FakeRepo:
    def __init__(
        self,
        rows: List[RestaurantRow],
        *,
        fail_ids: Optional[Set[int]] = None,
        conflict_ids: Optional[Set[int]] = None,
        stale_ids: Optional[Set[int]] = None,
    ) -> None:
        self.rows = {r.id: r for r in rows}
        self.fail_ids = set(fail_ids or set())
        self.conflict_ids = set(conflict_ids or set())
        self.stale_ids = set(stale_ids or set())
        self.updates: List[tuple] = []

    def list_restaurants(
        self,
        *,
        offset: int = 0,
        limit: Optional[int] = None,
        ids: Optional[List[int]] = None,
    ) -> List[RestaurantRow]:
        ordered = [self.rows[k] for k in sorted(self.rows)]
        if ids:
            id_set = set(ids)
            return [r for r in ordered if r.id in id_set]
        if offset > 0:
            ordered = ordered[offset:]
        if limit is not None and limit > 0:
            ordered = ordered[:limit]
        return ordered

    def get_image_url(self, restaurant_id: int) -> Optional[str]:
        return self.rows[restaurant_id].image_url

    def set_image_url_if_unchanged(
        self,
        restaurant_id: int,
        *,
        old_image_url: Optional[str],
        new_image_url: Optional[str],
    ) -> bool:
        if restaurant_id in self.fail_ids:
            raise RuntimeError("DB down")
        if restaurant_id in self.conflict_ids:
            raise IntegrityError("stmt", {}, Exception("uq_restaurants_image_url"))
        if restaurant_id in self.stale_ids:
            return False
        cur = self.rows[restaurant_id]
        if cur.image_url != old_image_url:
            return False
        self.rows[restaurant_id] = RestaurantRow(
            id=cur.id,
            name=cur.name,
            image_url=new_image_url,
            maps_url=cur.maps_url,
        )
        self.updates.append((restaurant_id, old_image_url, new_image_url))
        return True

    def list_referenced_restaurant_urls(self) -> Set[str]:
        return {r.image_url for r in self.rows.values() if r.image_url}


# Fake Playwright Page & Locator for offline DOM/block tests
class _FakeLocator:
    def __init__(self, items=None, text_val: str = "") -> None:
        self._items = items or []
        self._text = text_val

    def count(self) -> int:
        return len(self._items)

    @property
    def first(self):
        return self

    def get_attribute(self, name: str) -> Optional[str]:
        if not self._items:
            return None
        return self._items[0].get(name)

    def inner_text(self, timeout: int = 1500) -> str:
        return self._text


class _FakePage:
    def __init__(self, url: str, selectors: Dict[str, list], body_text: str = "") -> None:
        self.url = url
        self._selectors = selectors
        self._body_text = body_text

    def locator(self, sel: str) -> _FakeLocator:
        if sel == "body":
            return _FakeLocator([], text_val=self._body_text)
        return _FakeLocator(self._selectors.get(sel, []))


# ==============================================================================
# S6 & S10: URL CLASSIFICATION, UPSCALE, EXTRACT & BLOCK DETECTION
# ==============================================================================
@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://lh3.googleusercontent.com/p/AF1QipABC=w408-h306-k-no", PhotoKind.STORE),
        ("https://lh5.googleusercontent.com/gps-cs-s/XYZ=w800-h600-k-no", PhotoKind.STORE),
        ("https://lh3.googleusercontent.com/grass-cs/AABkmLePs=w1600-h1200-k-no", PhotoKind.STORE),
        ("https://lh3.googleusercontent.com/a/AATXAJz=s36-c-rp-mo-br100", PhotoKind.AVATAR),
        ("https://lh3.googleusercontent.com/p/AF1QipX=s40-p-k-no", PhotoKind.AVATAR),
        ("https://streetviewpixels-pa.googleapis.com/v1/thumbnail?panoid=abc", PhotoKind.STREETVIEW),
        ("https://geo0.ggpht.com/cbk?panoid=xyz", PhotoKind.STREETVIEW),
        ("https://maps.gstatic.com/tactile/pane/default_geocode-2x.png", PhotoKind.ICON),
        ("https://maps.google.com/maps/api/staticmap?center=21,105", PhotoKind.ICON),
    ],
)
def test_classify_image_url_matrix(url: str, expected: PhotoKind):
    assert classify_image_url(url) == expected


def test_upscale_and_source_key():
    u = "https://lh3.googleusercontent.com/p/AF1QipABC=w408-h306-k-no"
    assert upscale_google_photo_url(u) == "https://lh3.googleusercontent.com/p/AF1QipABC=w1600-h1200-k-no"
    assert source_key(u) == source_key("https://lh5.googleusercontent.com/p/AF1QipABC=w1600-h1200-k-no")

    signed = "https://lh3.googleusercontent.com/gps-cs-s/ABC?token=secret123"
    assert upscale_google_photo_url(signed) == signed


def test_detect_block_sorry_consent_rate_limit_and_normal():
    assert detect_block(_FakePage("https://www.google.com/sorry/index", {}), 200) == BlockKind.CAPTCHA
    assert detect_block(_FakePage("https://consent.google.com/m", {}), 200) == BlockKind.CONSENT
    assert (
        detect_block(
            _FakePage("https://www.google.com/maps/place/X", {'iframe[src*="recaptcha"], #captcha-form, .g-recaptcha': [{"src": "x"}]}),
            200,
        )
        == BlockKind.CAPTCHA
    )
    assert (
        detect_block(_FakePage("https://www.google.com/maps/place/X", {}), 429)
        == BlockKind.RATE_LIMIT
    )
    assert (
        detect_block(
            _FakePage("https://www.google.com/maps/place/X", {}, body_text="Our systems have detected unusual traffic"),
            200,
        )
        == BlockKind.CAPTCHA
    )
    assert detect_block(_FakePage("https://www.google.com/maps/place/Pho", {}), 200) is None


def test_extract_photo_from_page_skips_staticmap_and_avatar_and_respects_streetview():
    page_hero = _FakePage(
        "https://www.google.com/maps/place/A",
        {
            'button[jsaction*="heroHeaderImage"] img': [
                {"src": "https://lh3.googleusercontent.com/p/AF1QipHero=w408-h306-k-no"}
            ],
            'meta[property="og:image"]': [
                {"content": "https://maps.google.com/maps/api/staticmap?center=21,105"}
            ],
        },
    )
    cand = extract_photo_from_page(page_hero, [], include_streetview=False)
    assert cand is not None
    assert cand.via == "hero"
    assert cand.kind == PhotoKind.STORE

    # Chỉ có Street View + avatar reviewer -> mặc định None; include_streetview=True mới lấy
    page_sv = _FakePage(
        "https://www.google.com/maps/place/B",
        {
            'button[jsaction*="heroHeaderImage"] img': [
                {"src": "https://streetviewpixels-pa.googleapis.com/v1/thumbnail?panoid=sv1"}
            ]
        },
    )
    assert (
        extract_photo_from_page(
            page_sv,
            ["https://lh3.googleusercontent.com/a/user=s36-c"],
            include_streetview=False,
        )
        is None
    )
    cand_sv = extract_photo_from_page(page_sv, [], include_streetview=True)
    assert cand_sv is not None and cand_sv.kind == PhotoKind.STREETVIEW


# ==============================================================================
# S1-S11: PIPELINE, DEDUP, CAPTCHA CIRCUIT BREAKER, ROLLBACK & RESUME
# ==============================================================================
def test_s1_s2_s3_happy_skip_no_maps_and_already_synced(tmp_path: Path):
    img_bytes = _make_png(1400, 900)
    rows = [
        RestaurantRow(1, "Quán 1", "https://res.cloudinary.com/demo/ptc1/dishes/d1.jpg", "https://www.google.com/maps/place/1"),
        RestaurantRow(2, "Quán 2 (no maps)", "https://res.cloudinary.com/demo/ptc1/dishes/d2.jpg", None),
        RestaurantRow(3, "Quán 3 (ftp)", "https://res.cloudinary.com/demo/ptc1/dishes/d3.jpg", "ftp://bad.local/1"),
        RestaurantRow(4, "Quán 4 (synced)", "https://res.cloudinary.com/demo/ptc1/restaurants/4-abc.webp", "https://www.google.com/maps/place/4"),
    ]
    url1 = "https://lh3.googleusercontent.com/p/AF1Qip1=w408-h306-k-no"
    hires1 = upscale_google_photo_url(url1)
    fetcher = FakeFetcher({"https://www.google.com/maps/place/1": CandidatePhoto(url1, hires1, PhotoKind.STORE, "hero")})
    downloader = FakeDownloader({hires1: img_bytes})
    store = FakeStore()
    repo = FakeRepo(rows)
    deps = SyncDeps(fetcher, downloader, store, repo, Deduper(), StateStore(tmp_path / "state.jsonl"))
    opts = SyncOptions(out_dir=tmp_path, delay=0.0)

    code, results = run_sync(deps, opts, sleep_fn=lambda _: None)
    assert code == EXIT_OK
    by_id = {r["restaurant_id"]: r for r in results}
    assert by_id[1]["status"] == "updated"
    assert len(store.uploaded) == 1
    assert "ptc1/restaurants/1-" in store.uploaded[0]
    assert "ptc1/restaurants/" in (repo.get_image_url(1) or "")
    assert by_id[2]["status"] == "skipped_no_maps_url"
    assert by_id[3]["status"] == "skipped_no_maps_url"
    assert by_id[4]["status"] == "skipped_already_synced"
    # Quán 2, 3 giữ nguyên image_url cũ
    assert repo.get_image_url(2) == "https://res.cloudinary.com/demo/ptc1/dishes/d2.jpg"
    assert any(tmp_path.glob("backup-*.json"))
    assert any(tmp_path.glob("report-*.csv"))


def test_s4_s5_captcha_stops_immediately_and_consent_circuit_breaker(tmp_path: Path):
    rows = [
        RestaurantRow(1, "Q1", "https://old/1.jpg", "https://maps.google.com/1"),
        RestaurantRow(2, "Q2", "https://old/2.jpg", "https://maps.google.com/2"),
    ]
    fetcher = FakeFetcher({"https://maps.google.com/1": BlockedError(BlockKind.CAPTCHA)})
    deps = SyncDeps(fetcher, FakeDownloader({}), FakeStore(), FakeRepo(rows), Deduper(), StateStore(tmp_path / "s.jsonl"))
    code, _ = run_sync(deps, SyncOptions(out_dir=tmp_path, delay=0.0), sleep_fn=lambda _: None)
    assert code == EXIT_CAPTCHA_BLOCKED
    assert len(fetcher.calls) == 1  # Không chạm quán 2

    # Consent 3 lần liên tiếp -> circuit breaker exit 4
    rows3 = [RestaurantRow(i, f"Q{i}", None, f"https://maps.google.com/{i}") for i in range(1, 5)]
    fetcher3 = FakeFetcher({f"https://maps.google.com/{i}": BlockedError(BlockKind.CONSENT) for i in range(1, 5)})
    deps3 = SyncDeps(fetcher3, FakeDownloader({}), FakeStore(), FakeRepo(rows3), Deduper(), StateStore(tmp_path / "s3.jsonl"))
    code3, _ = run_sync(deps3, SyncOptions(out_dir=tmp_path, delay=0.0, consent_circuit_limit=3), sleep_fn=lambda _: None)
    assert code3 == EXIT_CONSENT_CIRCUIT_BREAK
    assert len(fetcher3.calls) == 3


def test_s7_rejects_small_corrupt_animated_oversized_and_releases_claim(tmp_path: Path):
    rows = [
        RestaurantRow(1, "Too small", "https://old/1.jpg", "https://maps/1"),
        RestaurantRow(2, "Animated", "https://old/2.jpg", "https://maps/2"),
        RestaurantRow(3, "Too large", "https://old/3.jpg", "https://maps/3"),
        RestaurantRow(4, "Download err", "https://old/4.jpg", "https://maps/4"),
    ]
    u = lambda i: f"https://lh3.googleusercontent.com/p/IMG{i}=w1600-h1200-k-no"
    fetcher = FakeFetcher({f"https://maps/{i}": CandidatePhoto(u(i), u(i), PhotoKind.STORE, "hero") for i in range(1, 5)})
    downloader = FakeDownloader(
        {
            u(1): _make_png(200, 200),
            u(2): _make_animated_webp(),
            u(3): TooLargeError("too big"),
            u(4): DownloadError("404"),
        }
    )
    store = FakeStore()
    repo = FakeRepo(rows)
    deduper = Deduper()
    deps = SyncDeps(fetcher, downloader, store, repo, deduper, StateStore(tmp_path / "s.jsonl"))
    code, results = run_sync(deps, SyncOptions(out_dir=tmp_path, delay=0.0), sleep_fn=lambda _: None)
    assert code == EXIT_OK
    by_id = {r["restaurant_id"]: r for r in results}
    assert by_id[1]["status"] == "rejected_too_small"
    assert by_id[2]["status"] == "rejected_invalid_image"
    assert by_id[3]["status"] == "error"
    assert by_id[4]["status"] == "error"
    assert len(store.uploaded) == 0
    assert repo.get_image_url(1) == "https://old/1.jpg"


def test_s8_dedup_source_and_sha256_deterministic(tmp_path: Path):
    same_png = _make_png(700, 500, color=(99, 88, 77))
    rows = [
        RestaurantRow(1, "Winner", None, "https://maps/1"),
        RestaurantRow(2, "Dup Source", None, "https://maps/2"),
        RestaurantRow(3, "Dup Hash", None, "https://maps/3"),
    ]
    u1 = "https://lh3.googleusercontent.com/p/SAME_SRC=w408-h306-k-no"
    u2 = "https://lh5.googleusercontent.com/p/SAME_SRC=w800-h600-k-no"
    u3 = "https://lh3.googleusercontent.com/p/DIFF_SRC_SAME_BYTES=w800-h600-k-no"
    fetcher = FakeFetcher(
        {
            "https://maps/1": CandidatePhoto(u1, upscale_google_photo_url(u1), PhotoKind.STORE, "hero"),
            "https://maps/2": CandidatePhoto(u2, upscale_google_photo_url(u2), PhotoKind.STORE, "hero"),
            "https://maps/3": CandidatePhoto(u3, upscale_google_photo_url(u3), PhotoKind.STORE, "hero"),
        }
    )
    downloader = FakeDownloader(
        {
            upscale_google_photo_url(u1): same_png,
            upscale_google_photo_url(u3): same_png,
        }
    )
    store = FakeStore()
    repo = FakeRepo(rows)
    deps = SyncDeps(fetcher, downloader, store, repo, Deduper(), StateStore(tmp_path / "s.jsonl"))
    code, results = run_sync(deps, SyncOptions(out_dir=tmp_path, delay=0.0, concurrency=1), sleep_fn=lambda _: None)
    assert code == EXIT_OK
    by_id = {r["restaurant_id"]: r for r in results}
    assert by_id[1]["status"] == "updated"
    assert by_id[2]["status"] == "duplicate_source"
    assert by_id[2]["winner_id"] == 1
    assert by_id[3]["status"] == "duplicate_hash"
    assert by_id[3]["winner_id"] == 1
    assert len(store.uploaded) == 1


def test_s9_s10_db_failure_conflict_and_stale_destroy_cloudinary_asset(tmp_path: Path):
    png = _make_png(600, 600)
    rows = [
        RestaurantRow(1, "DB fail", "https://old/1.jpg", "https://maps/1"),
        RestaurantRow(2, "DB conflict", "https://old/2.jpg", "https://maps/2"),
        RestaurantRow(3, "Stale", "https://old/3.jpg", "https://maps/3"),
    ]
    fetcher = FakeFetcher(
        {
            f"https://maps/{i}": CandidatePhoto(
                f"https://lh3.googleusercontent.com/p/U{i}=w800-h600-k-no",
                f"https://lh3.googleusercontent.com/p/U{i}=w1600-h1200-k-no",
                PhotoKind.STORE,
                "hero",
            )
            for i in (1, 2, 3)
        }
    )
    # 3 ảnh màu khác nhau để không trùng sha256
    downloader = FakeDownloader(
        {
            "https://lh3.googleusercontent.com/p/U1=w1600-h1200-k-no": _make_png(600, 600, (10, 20, 30)),
            "https://lh3.googleusercontent.com/p/U2=w1600-h1200-k-no": _make_png(600, 600, (40, 50, 60)),
            "https://lh3.googleusercontent.com/p/U3=w1600-h1200-k-no": _make_png(600, 600, (70, 80, 90)),
        }
    )
    store = FakeStore()
    repo = FakeRepo(rows, fail_ids={1}, conflict_ids={2}, stale_ids={3})
    deps = SyncDeps(fetcher, downloader, store, repo, Deduper(), StateStore(tmp_path / "s.jsonl"))
    code, results = run_sync(deps, SyncOptions(out_dir=tmp_path, delay=0.0), sleep_fn=lambda _: None)
    assert code == EXIT_OK
    assert set(store.destroyed) == set(store.uploaded)
    assert len(store.destroyed) == 3
    by_id = {r["restaurant_id"]: r for r in results}
    assert by_id[3]["status"] == "stale_skipped"
    assert repo.get_image_url(1) == "https://old/1.jpg"


def test_s11_dry_run_resume_reconcile_rollback_and_cli_validation(tmp_path: Path):
    with pytest.raises(SystemExit):
        parse_args(["--concurrency", "4"])

    png = _make_png(800, 600)
    rows = [RestaurantRow(1, "Q1", "https://old/1.jpg", "https://maps/1")]
    u1 = "https://lh3.googleusercontent.com/p/DRY=w800-h600-k-no"
    fetcher = FakeFetcher({"https://maps/1": CandidatePhoto(u1, upscale_google_photo_url(u1), PhotoKind.STORE, "hero")})
    downloader = FakeDownloader({upscale_google_photo_url(u1): png})
    store = FakeStore()
    repo = FakeRepo(rows)

    # Dry-run: 0 upload, 0 DB write
    deps_dry = SyncDeps(fetcher, downloader, store, repo, Deduper(), StateStore(tmp_path / "dry.jsonl"))
    code_dry, res_dry = run_sync(deps_dry, SyncOptions(dry_run=True, out_dir=tmp_path, delay=0.0), sleep_fn=lambda _: None)
    assert code_dry == EXIT_OK
    assert res_dry[0]["status"] == "dry_run_ok"
    assert len(store.uploaded) == 0
    assert repo.get_image_url(1) == "https://old/1.jpg"

    # Resume: giả lập bản ghi 1 đang kẹt ở `uploaded` -> reconcile hoàn tất DB không upload lần 2
    state_path = tmp_path / "state.jsonl"
    st = StateStore(state_path)
    st.write_event(
        1,
        "uploaded",
        public_id="ptc1/restaurants/1-abc",
        url="https://res.cloudinary.com/demo/image/upload/v1/ptc1/restaurants/1-abc.webp",
        sha256="abc",
    )
    fetcher_empty = FakeFetcher({})
    deps_res = SyncDeps(fetcher_empty, FakeDownloader({}), store, repo, Deduper(), st)
    code_res, _ = run_sync(deps_res, SyncOptions(resume=True, out_dir=tmp_path, delay=0.0), sleep_fn=lambda _: None)
    assert code_res == EXIT_OK
    assert len(fetcher_empty.calls) == 0
    assert repo.get_image_url(1) == "https://res.cloudinary.com/demo/image/upload/v1/ptc1/restaurants/1-abc.webp"

    # Rollback khôi phục từ backup
    backups = sorted(tmp_path.glob("backup-*.json"))
    assert len(backups) >= 1
    restored = run_rollback(backups[-1], state_path, repo, store)
    assert restored == 1
    assert repo.get_image_url(1) == "https://old/1.jpg"
    assert "ptc1/restaurants/1-abc" in store.destroyed

    # Reconcile orphans
    orphan_store = FakeStore(managed=["ptc1/restaurants/1-abc", "ptc1/restaurants/orphan-999"])
    repo_ref = FakeRepo(
        [RestaurantRow(1, "Q1", "https://res.cloudinary.com/demo/image/upload/v1/ptc1/restaurants/1-abc.webp", None)]
    )
    orphans = run_reconcile_orphans(repo_ref, orphan_store, apply=True)
    assert orphans == ["ptc1/restaurants/orphan-999"]
    assert orphan_store.destroyed == ["ptc1/restaurants/orphan-999"]
