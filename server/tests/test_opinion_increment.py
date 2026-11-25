import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from server.app.core.security import hash_password
from server.app.db.init_db import migrate_option_users_to_opinion
from server.app.models.category import Category
from server.app.models.opinion import Opinion
from server.app.models.user import User


@pytest.fixture
def opinion_user(db_session: Session) -> User:
    user = User(
        email="opinion_test_user@example.com",
        hashed_password=hash_password("123456"),
        full_name="Người Dùng Test Opinion",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def opinion_category(db_session: Session) -> Category:
    cat = Category(
        name="Phở & Bún Test Opinion",
        description="Danh mục dùng cho test opinion",
    )
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)
    return cat


def test_increment_opinion_happy_path_and_upsert(
    client: TestClient,
    opinion_user: User,
    opinion_category: Category,
    db_session: Session,
):
    """Happy path: lần đầu ấn món tạo mới opinion với score=1, lần sau cộng dồn lên 2."""
    res1 = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json={"category_id": opinion_category.id},
    )
    assert res1.status_code == status.HTTP_200_OK
    d1 = res1.json()
    assert d1["user_id"] == opinion_user.id
    assert d1["category_id"] == opinion_category.id
    assert d1["score"] == 1
    assert d1["hide"] is False

    res2 = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json={"category_id": opinion_category.id},
    )
    assert res2.status_code == status.HTTP_200_OK
    d2 = res2.json()
    assert d2["id"] == d1["id"]
    assert d2["score"] == 2

    # Xác nhận chỉ có đúng 1 bản ghi trong bảng opinion
    rows = db_session.scalars(
        select(Opinion).where(
            Opinion.user_id == opinion_user.id,
            Opinion.category_id == opinion_category.id,
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].score == 2


def test_increment_opinion_preserves_hide_and_caps_at_100(
    client: TestClient,
    opinion_user: User,
    opinion_category: Category,
    db_session: Session,
):
    """Edge: giữ nguyên hide=True nếu đã tồn tại và chặn trần score tại 100."""
    existing = Opinion(
        user_id=opinion_user.id,
        category_id=opinion_category.id,
        hide=True,
        score=99,
    )
    db_session.add(existing)
    db_session.commit()

    res1 = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json={"category_id": opinion_category.id, "delta": 1},
    )
    assert res1.status_code == status.HTTP_200_OK
    assert res1.json()["score"] == 100
    assert res1.json()["hide"] is True

    # Vượt trần 100 -> vẫn giữ 100
    res2 = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json={"category_id": opinion_category.id, "delta": 5},
    )
    assert res2.status_code == status.HTTP_200_OK
    assert res2.json()["score"] == 100


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"category_id": None},
        {"category_id": "abc"},
        {"category_id": 0},
        {"category_id": -5},
        {"category_id": 1, "delta": 0},
        {"category_id": 1, "delta": -1},
        {"category_id": 1, "delta": 11},
    ],
)
def test_increment_opinion_invalid_payload_s1_s2(
    client: TestClient,
    opinion_user: User,
    db_session: Session,
    payload: dict,
):
    """Case SAI (S1, S2): thiếu/sai kiểu/ngoài biên trả 422 và không ghi vào DB."""
    before_count = db_session.query(Opinion).filter_by(user_id=opinion_user.id).count()
    res = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json=payload,
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    after_count = db_session.query(Opinion).filter_by(user_id=opinion_user.id).count()
    assert after_count == before_count


def test_increment_opinion_not_found_s3(
    client: TestClient,
    opinion_user: User,
    opinion_category: Category,
    db_session: Session,
):
    """Case SAI (S3): user_id hoặc category_id không tồn tại trả 404, không tạo bản ghi rác."""
    res_user = client.post(
        "/api/v1/users/999999/opinions/increment",
        json={"category_id": opinion_category.id},
    )
    assert res_user.status_code == status.HTTP_404_NOT_FOUND
    assert "traceback" not in res_user.text.lower()

    res_cat = client.post(
        f"/api/v1/users/{opinion_user.id}/opinions/increment",
        json={"category_id": 999999},
    )
    assert res_cat.status_code == status.HTTP_404_NOT_FOUND
    assert db_session.query(Opinion).filter_by(user_id=opinion_user.id).count() == 0


def test_migrate_option_users_to_opinion_idempotent(db_session: Session):
    """Kiểm tra hàm migrate_option_users_to_opinion chạy idempotent trên PostgreSQL."""
    conn = db_session.connection()
    migrate_option_users_to_opinion(conn)
    has_opinion = conn.execute(text("SELECT to_regclass('public.opinion') IS NOT NULL")).scalar()
    has_score_col = conn.execute(
        text(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'opinion' AND column_name = 'score'
            )
            """
        )
    ).scalar()
    assert has_opinion is True
    assert has_score_col is True
