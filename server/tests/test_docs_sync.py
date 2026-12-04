"""Kiểm thử đối chiếu đồng bộ giữa tài liệu/sơ đồ thiết kế (`docs/`, `scripts/`) và mã nguồn `server/app/` (`REQ-100`)."""

import ast
import copy
import inspect
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import openpyxl
import pytest
from sqlmodel import SQLModel

import server.app.models  # noqa: F401  # Nạp toàn bộ 25 model ORM vào SQLModel.metadata
from scripts.diagrams.render_class_diagram import (
    ClassBox,
    build_classes as build_class_boxes,
    generate_svg as generate_class_svg,
)
from scripts.diagrams.render_diagrams import extract_all_mermaid, extract_mermaid
from scripts.diagrams.render_erd import (
    Table as ErdTable,
    build_tables as build_erd_tables,
    generate_svg as generate_erd_svg,
)
from server.app.main import app as fastapi_app
from server.app.schemas.category import CategoryCreate, CategoryResponse
from server.app.schemas.common import RoleLoginResponse
from server.app.schemas.dish import DishCreate, DishResponse
from server.app.schemas.restaurant import RestaurantCreate, RestaurantResponse

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"
SPECS_DIR = DOCS_DIR / "specs"
DIAGRAMS_DIR = DOCS_DIR / "diagrams"
GUIDES_DIR = DOCS_DIR / "guides"
SCRIPTS_DIR = REPO_ROOT / "scripts"
SERVICES_DIR = REPO_ROOT / "server" / "app" / "services"

MAIN_SERVICE_FILES: Dict[str, str] = {
    "UserService": "user_service.py",
    "AdminService": "admin_service.py",
    "RestaurantService": "restaurant_service.py",
    "DishService": "dish_service.py",
    "CategoryService": "category_service.py",
    "RecommendationService": "recommendation_service.py",
    "WeatherService": "weather_service.py",
    "HubPrecomputeService": "hub_precompute_service.py",
    "MapService": "map_service.py",
}

DTO_CLASSES: Dict[str, Any] = {
    "RoleLoginResponse": RoleLoginResponse,
    "RestaurantCreate": RestaurantCreate,
    "RestaurantResponse": RestaurantResponse,
    "DishCreate": DishCreate,
    "DishResponse": DishResponse,
    "CategoryCreate": CategoryCreate,
    "CategoryResponse": CategoryResponse,
}

HTTP_ENDPOINT_RE = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/api/v1/[A-Za-z0-9_./{}-]+)"
)


def normalize_api_path(path: str) -> str:
    """Chuẩn hóa path FastAPI: bỏ query string/dấu câu cuối và đồng nhất param `{...}` -> `{param}`."""
    clean = path.split("?", 1)[0].rstrip(".,;:`'\")")
    return re.sub(r"\{[^}]+\}", "{param}", clean)


def extract_orm_schema() -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]]]:
    """Trích xuất tập bảng/cột ORM thực tế theo tên bảng và tên lớp Python."""
    table_cols: Dict[str, Set[str]] = {}
    class_attrs: Dict[str, Set[str]] = {}

    def _walk(cls: type) -> None:
        for sub in cls.__subclasses__():
            if hasattr(sub, "__table__"):
                cols = {c.name for c in sub.__table__.columns}
                table_cols[sub.__table__.name.lower()] = cols
                attrs = set(cols) | {
                    name
                    for name, _ in inspect.getmembers(sub)
                    if not name.startswith("_")
                }
                class_attrs[sub.__name__] = attrs
            _walk(sub)

    _walk(SQLModel)
    return table_cols, class_attrs


def extract_service_methods_ast() -> Dict[str, Set[str]]:
    """Trích xuất toàn bộ tên method của 9 Service chính bằng Python AST."""
    result: Dict[str, Set[str]] = {}
    for cls_name, filename in MAIN_SERVICE_FILES.items():
        tree = ast.parse((SERVICES_DIR / filename).read_text(encoding="utf-8"))
        methods: Set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == cls_name:
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        methods.add(item.name)
        result[cls_name] = methods
    return result


def extract_fastapi_routes() -> Set[Tuple[str, str]]:
    """Thu thập toàn bộ cặp `(HTTP_METHOD, normalized_path)` đang đăng ký trên FastAPI app."""
    routes: Set[Tuple[str, str]] = set()
    for route in fastapi_app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if not path or not methods:
            continue
        norm_path = normalize_api_path(path)
        for method in methods:
            if method in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                routes.add((method, norm_path))
    return routes


def parse_database_md_sections(md_text: str) -> Tuple[Dict[str, Set[str]], List[str]]:
    """Phân tích khối `erDiagram` và danh sách tiêu đề `### 3.x.` trong `docs/database.md`."""
    match = re.search(r"```mermaid\s*\nerDiagram\s*\n(.*?)\n```", md_text, re.DOTALL)
    er_body = match.group(1) if match else ""
    entities: Dict[str, Set[str]] = {}
    current: Optional[str] = None
    for raw_line in er_body.splitlines():
        line = raw_line.strip()
        start_match = re.match(r"^([A-Z0-9_]+)\s*\{$", line)
        if start_match:
            current = start_match.group(1).lower()
            entities[current] = set()
        elif line == "}" and current is not None:
            current = None
        elif current is not None and line:
            parts = line.split()
            if len(parts) >= 2:
                entities[current].add(parts[1])

    headings = re.findall(r"^###\s+(3\.[0-9A-Za-z]+)\.\s+", md_text, re.MULTILINE)
    return entities, headings


def parse_class_diagram_md(md_text: str) -> Dict[str, Dict[str, Set[str]]]:
    """Phân tích các class, thuộc tính và method trong khối `classDiagram` của `docs/class-diagram.md`."""
    match = re.search(r"```mermaid\s*\nclassDiagram\s*\n(.*?)\n```", md_text, re.DOTALL)
    body = match.group(1) if match else ""
    parsed: Dict[str, Dict[str, Set[str]]] = {}
    current: Optional[str] = None
    for raw_line in body.splitlines():
        line = raw_line.strip()
        start_match = re.match(r"^class\s+([A-Za-z0-9_]+)\s*\{$", line)
        if start_match:
            current = start_match.group(1)
            parsed[current] = {"attrs": set(), "methods": set()}
        elif line == "}" and current is not None:
            current = None
        elif current is not None and line:
            if "(" in line:
                m_name = line.lstrip("+-#~").split("(", 1)[0].strip()
                parsed[current]["methods"].add(m_name)
            else:
                attr_name = line.split()[-1].strip()
                parsed[current]["attrs"].add(attr_name)
    return parsed


def extract_endpoints_from_text(text: str) -> List[Tuple[str, str]]:
    """Trích xuất mọi endpoint `(METHOD, normalized_path)` xuất hiện trong chuỗi tài liệu/script."""
    return [
        (method, normalize_api_path(raw_path))
        for method, raw_path in HTTP_ENDPOINT_RE.findall(text)
    ]


def validate_erd_sync(
    erd_tables: Dict[str, ErdTable],
    orm_tables: Dict[str, Set[str]],
    db_md_text: str,
) -> List[str]:
    """Kiểm tra đồng bộ giữa `render_erd.py`, `docs/database.md` và ORM models."""
    errors: List[str] = []
    erd_cols = {k.lower(): {c.name for c in tbl.cols} for k, tbl in erd_tables.items()}

    missing_in_erd = sorted(set(orm_tables) - set(erd_cols))
    extra_in_erd = sorted(set(erd_cols) - set(orm_tables))
    if missing_in_erd:
        errors.append(f"ERD thieu bang ORM: {missing_in_erd}")
    if extra_in_erd:
        errors.append(f"ERD thua bang khong co trong ORM: {extra_in_erd}")

    for tbl in sorted(set(orm_tables) & set(erd_cols)):
        miss_cols = sorted(orm_tables[tbl] - erd_cols[tbl])
        extra_cols = sorted(erd_cols[tbl] - orm_tables[tbl])
        if miss_cols:
            errors.append(f"ERD bang {tbl} thieu cot: {miss_cols}")
        if extra_cols:
            errors.append(f"ERD bang {tbl} thua cot: {extra_cols}")

    md_entities, headings = parse_database_md_sections(db_md_text)
    if set(md_entities) != set(orm_tables):
        errors.append(
            f"database.md erDiagram lech tap bang: thieu={sorted(set(orm_tables)-set(md_entities))}, thua={sorted(set(md_entities)-set(orm_tables))}"
        )
    for tbl in sorted(set(orm_tables) & set(md_entities)):
        miss_md = sorted(orm_tables[tbl] - md_entities[tbl])
        if miss_md:
            errors.append(f"database.md erDiagram bang {tbl} thieu cot: {miss_md}")

    expected_headings = [f"3.{i}" for i in range(1, len(orm_tables) + 1)]
    if headings != expected_headings:
        errors.append(
            f"database.md danh so muc 3.x khong lien tuc: thuc te={headings}, ky vong={expected_headings}"
        )
    if "ck_users_status" not in db_md_text:
        errors.append("database.md thieu mo ta rang buoc ck_users_status cho users.status")

    return errors


def validate_class_diagram_sync(
    class_boxes: Dict[str, ClassBox],
    md_classes: Dict[str, Dict[str, Set[str]]],
    orm_class_attrs: Dict[str, Set[str]],
    dto_fields: Dict[str, Set[str]],
    service_methods: Dict[str, Set[str]],
) -> List[str]:
    """Kiểm tra đồng bộ giữa `render_class_diagram.py`, `docs/class-diagram.md` và code thật."""
    errors: List[str] = []

    for svc_name in service_methods:
        if svc_name not in class_boxes:
            errors.append(f"render_class_diagram.py thieu Service: {svc_name}")
        if svc_name not in md_classes:
            errors.append(f"class-diagram.md thieu Service: {svc_name}")

    for ent_name in orm_class_attrs:
        if ent_name not in class_boxes:
            errors.append(f"render_class_diagram.py thieu Entity: {ent_name}")
        if ent_name not in md_classes:
            errors.append(f"class-diagram.md thieu Entity: {ent_name}")

    for name, box in class_boxes.items():
        if box.stereotype == "entity":
            real_attrs = orm_class_attrs.get(name, set())
            for attr in box.attrs:
                col_name = attr.split()[-1].strip()
                if col_name not in real_attrs:
                    errors.append(f"render_class_diagram.py Entity {name} sai thuoc tinh: {col_name}")
        elif box.stereotype == "DTO":
            real_fields = dto_fields.get(name, set())
            for attr in box.attrs:
                field_name = attr.split()[-1].strip()
                if field_name not in real_fields:
                    errors.append(f"render_class_diagram.py DTO {name} sai field: {field_name}")
        elif box.stereotype == "service":
            real_methods = service_methods.get(name, set())
            for method in box.methods:
                m_name = method.lstrip("+-#~").split("(", 1)[0].strip()
                if m_name not in real_methods:
                    errors.append(f"render_class_diagram.py Service {name} sai method: {m_name}")

    if "User" in class_boxes:
        user_box_attrs = {a.split()[-1].strip() for a in class_boxes["User"].attrs}
        if "status" not in user_box_attrs:
            errors.append("render_class_diagram.py User thieu status")
    if "User" in md_classes and "status" not in md_classes["User"]["attrs"]:
        errors.append("class-diagram.md User thieu status")

    for name, info in md_classes.items():
        if name in orm_class_attrs:
            for attr in info["attrs"]:
                if attr not in orm_class_attrs[name]:
                    errors.append(f"class-diagram.md Entity {name} sai thuoc tinh: {attr}")
        elif name in dto_fields:
            for attr in info["attrs"]:
                if attr not in dto_fields[name]:
                    errors.append(f"class-diagram.md DTO {name} sai field: {attr}")
        elif name in service_methods:
            for m_name in info["methods"]:
                if m_name not in service_methods[name]:
                    errors.append(f"class-diagram.md Service {name} sai method: {m_name}")

    return errors


def validate_docs_endpoints(
    doc_sources: Dict[str, str],
    fastapi_routes: Set[Tuple[str, str]],
) -> List[str]:
    """Đối chiếu mọi endpoint được ghi trong tài liệu/script với `app.routes` thực tế."""
    errors: List[str] = []
    for doc_name, content in doc_sources.items():
        for method, norm_path in extract_endpoints_from_text(content):
            if (method, norm_path) not in fastapi_routes:
                errors.append(f"{doc_name} chua endpoint khong ton tai: {method} {norm_path}")
    return errors


def validate_svg_geometry(
    svg_text: str,
    boxes: Optional[Iterable[Any]] = None,
    allow_html_foreign_object: bool = False,
) -> List[str]:
    """Kiểm tra XML SVG hợp lệ, không tràn chữ và các box không giao cắt/vượt viewBox."""
    errors: List[str] = []
    if not svg_text.strip():
        return ["SVG rong"]

    normalized_svg = svg_text
    if allow_html_foreign_object and "<foreignObject" in svg_text:
        normalized_svg = re.sub(r"<br\s*>", "<br/>", svg_text)

    try:
        root = ET.fromstring(normalized_svg)
    except ET.ParseError as exc:
        return [f"SVG XML khong hop le: {exc}"]

    if not root.tag.endswith("svg"):
        errors.append("The goc SVG khong hop le")

    view_box = root.attrib.get("viewBox", "")
    vb_parts = view_box.split()
    vb_w = float(vb_parts[2]) if len(vb_parts) == 4 else float(root.attrib.get("width", 0) or 0)
    vb_h = float(vb_parts[3]) if len(vb_parts) == 4 else float(root.attrib.get("height", 0) or 0)

    if boxes is None:
        return errors

    box_list = list(boxes)
    for b in box_list:
        if b.x < 0 or b.y < 0 or (b.x + b.w) > vb_w or (b.y + b.h) > vb_h:
            errors.append(f"Box {b.name} vuot bien viewBox ({vb_w}x{vb_h})")

        lines: List[str] = []
        if hasattr(b, "cols"):
            lines = [f"{c.key} {c.name} {c.dtype}".strip() for c in b.cols]
        else:
            lines = list(getattr(b, "attrs", [])) + list(getattr(b, "methods", []))

        for item in lines:
            est_w = len(item) * 5.9 + 16
            if est_w > b.w:
                errors.append(f"Box {b.name} tran chu '{item}' ({est_w:.1f}px > {b.w}px)")

    for i, b1 in enumerate(box_list):
        for b2 in box_list[i + 1 :]:
            overlap_x = b1.x < (b2.x + b2.w) and (b1.x + b1.w) > b2.x
            overlap_y = b1.y < (b2.y + b2.h) and (b1.y + b1.h) > b2.y
            if overlap_x and overlap_y:
                errors.append(f"Box {b1.name} va {b2.name} bi chong de len nhau")

    return errors


def validate_manual_qa_cases(case_rows: Sequence[Tuple[str, str]]) -> List[str]:
    """Kiểm tra danh sách `(case_id, row_text)` không trùng ID và không chứa API lỗi thời."""
    errors: List[str] = []
    seen: Set[str] = set()
    for tc_id, text in case_rows:
        if tc_id in seen:
            errors.append(f"Trung ID test case thu cong: {tc_id}")
        seen.add(tc_id)
        if "POST /api/v1/recommendations" in text:
            errors.append(f"{tc_id} van dung API loi thoi POST /api/v1/recommendations")
    return errors


# ==============================================================================
# CASE ĐÚNG (POSITIVE TESTS)
# ==============================================================================


def test_erd_and_database_md_match_orm():
    orm_tables, _ = extract_orm_schema()
    erd_tables = build_erd_tables()
    db_md_text = (SPECS_DIR / "database.md").read_text(encoding="utf-8")

    errors = validate_erd_sync(erd_tables, orm_tables, db_md_text)
    assert errors == []
    assert len(erd_tables) == 25
    assert "status" in {c.name for c in erd_tables["USERS"].cols}


def test_class_diagram_script_and_md_match_source():
    _, orm_class_attrs = extract_orm_schema()
    dto_fields = {name: set(cls.model_fields.keys()) for name, cls in DTO_CLASSES.items()}
    service_methods = extract_service_methods_ast()
    class_boxes = build_class_boxes()
    md_classes = parse_class_diagram_md((SPECS_DIR / "class-diagram.md").read_text(encoding="utf-8"))

    errors = validate_class_diagram_sync(
        class_boxes=class_boxes,
        md_classes=md_classes,
        orm_class_attrs=orm_class_attrs,
        dto_fields=dto_fields,
        service_methods=service_methods,
    )
    assert errors == []
    assert len(class_boxes) == 41


def test_sequence_activity_and_qa_endpoints_match_fastapi():
    fastapi_routes = extract_fastapi_routes()
    doc_sources = {
        "docs/specs/sequence-diagrams.md": (SPECS_DIR / "sequence-diagrams.md").read_text(encoding="utf-8"),
        "docs/specs/activity-diagram.md": (SPECS_DIR / "activity-diagram.md").read_text(encoding="utf-8"),
        "docs/specs/use-cases.md": (SPECS_DIR / "use-cases.md").read_text(encoding="utf-8"),
        "docs/guides/manual-test-guide.md": (GUIDES_DIR / "manual-test-guide.md").read_text(encoding="utf-8"),
        "scripts/reports/export_manual_test_cases_excel.py": (
            SCRIPTS_DIR / "reports" / "export_manual_test_cases_excel.py"
        ).read_text(encoding="utf-8"),
    }

    errors = validate_docs_endpoints(doc_sources, fastapi_routes)
    assert errors == []
    assert len(extract_all_mermaid(str(SPECS_DIR / "sequence-diagrams.md"))) == 11
    assert len(extract_all_mermaid(str(SPECS_DIR / "activity-diagram.md"))) == 7


def test_rendered_svgs_pngs_and_excel_valid():
    erd_svg = generate_erd_svg()
    cls_svg = generate_class_svg()

    assert validate_svg_geometry(erd_svg, build_erd_tables().values()) == []
    assert validate_svg_geometry(cls_svg, build_class_boxes().values()) == []

    expected_pairs = [
        "erd-diagram",
        "class-diagram",
        "architecture-diagram",
        "uml-uc-overview",
        "act-overall",
        "act-auth-nav",
        "act-cars-recommendation",
        "act-map-routing",
        "act-nutrition-survey",
        "act-web-admin",
        "act-notifications",
        "seq-auth",
        "seq-restaurant-create",
        "seq-spatial-search",
        "seq-map-geocoding",
        "seq-dish-create",
        "seq-dish-filter",
        "seq-favourite",
        "seq-categories",
        "seq-user-profile",
        "seq-cars-recommendation",
        "seq-review-report",
    ]
    assert len(expected_pairs) == 22
    for stem in expected_pairs:
        svg_path = DIAGRAMS_DIR / f"{stem}.svg"
        png_path = DIAGRAMS_DIR / f"{stem}.png"
        assert svg_path.exists() and svg_path.stat().st_size > 0
        assert png_path.exists() and png_path.stat().st_size > 0
        assert validate_svg_geometry(
            svg_path.read_text(encoding="utf-8"),
            allow_html_foreign_object=True,
        ) == []

    excel_path = DOCS_DIR / "reports" / "PTC1_Manual_Test_Cases.xlsx"
    assert excel_path.exists() and excel_path.stat().st_size > 0
    wb = openpyxl.load_workbook(excel_path, read_only=True)
    try:
        case_rows: List[Tuple[str, str]] = []
        for sheet_name in ("Mobile App (Thực Khách)", "Web Admin (Quản Trị)", "Backend API (Swagger)"):
            assert sheet_name in wb.sheetnames
            ws = wb[sheet_name]
            for row in ws.iter_rows(min_row=4, values_only=True):
                if row and len(row) > 1 and isinstance(row[1], str) and row[1].startswith("TC-"):
                    joined = " ".join(str(cell or "") for cell in row)
                    case_rows.append((row[1], joined))
        assert len(case_rows) >= 30
        assert validate_manual_qa_cases(case_rows) == []
        tc_api_05 = next((txt for cid, txt in case_rows if cid == "TC-API-05"), "")
        assert "GET /api/v1/recommendations/contextual" in tc_api_05
    finally:
        wb.close()


# ==============================================================================
# CASE SAI (NEGATIVE / MUTATION TESTS — QUÉT S1..S11)
# S4 (Authentication) & S5 (Authorization) không áp dụng trực tiếp vì đây là
# bộ validator tài liệu tĩnh offline không có phiên đăng nhập/RBAC; tuy nhiên
# S6 & endpoint check vẫn bắt lỗi nếu đường dẫn `/admin/...` bị viết sai.
# ==============================================================================


def test_s1_missing_or_empty_items_detected():
    orm_tables, orm_class_attrs = extract_orm_schema()
    erd_tables = copy.deepcopy(build_erd_tables())
    erd_tables["USERS"].cols = [c for c in erd_tables["USERS"].cols if c.name != "status"]
    db_md_text = (SPECS_DIR / "database.md").read_text(encoding="utf-8")

    erd_errors = validate_erd_sync(erd_tables, orm_tables, db_md_text)
    assert any("users" in e and "status" in e for e in erd_errors)

    dto_fields = {name: set(cls.model_fields.keys()) for name, cls in DTO_CLASSES.items()}
    service_methods = extract_service_methods_ast()
    md_classes = copy.deepcopy(parse_class_diagram_md((SPECS_DIR / "class-diagram.md").read_text(encoding="utf-8")))
    md_classes.pop("RecommendationService")

    cls_errors = validate_class_diagram_sync(
        build_class_boxes(), md_classes, orm_class_attrs, dto_fields, service_methods
    )
    assert any("RecommendationService" in e for e in cls_errors)
    assert validate_svg_geometry("") == ["SVG rong"]


def test_s2_svg_overflow_overlap_and_section_number_gap_detected():
    narrow_box = ClassBox("TestOverflow", "service", 10, 10, 100, [], ["+get_contextual_recommendations(db, lat, lon)"])
    overlap_box = ClassBox("TestOverlap", "service", 20, 20, 200, [], [])
    svg_stub = '<svg xmlns="http://www.w3.org/2000/svg" width="500" height="500" viewBox="0 0 500 500"></svg>'

    geo_errors = validate_svg_geometry(svg_stub, [narrow_box, overlap_box])
    assert any("tran chu" in e for e in geo_errors)
    assert any("chong de" in e for e in geo_errors)

    bad_db_md = (SPECS_DIR / "database.md").read_text(encoding="utf-8").replace("### 3.5. ", "### 3.6. ", 1)
    orm_tables, _ = extract_orm_schema()
    erd_errors = validate_erd_sync(build_erd_tables(), orm_tables, bad_db_md)
    assert any("danh so muc 3.x" in e for e in erd_errors)


def test_s3_broken_or_unescaped_xml_injection_detected():
    malicious_svg = '<svg xmlns="http://www.w3.org/2000/svg"><text><script>alert(1)&</text></svg>'
    errors = validate_svg_geometry(malicious_svg)
    assert any("XML khong hop le" in e for e in errors)


@pytest.mark.parametrize(
    ("doc_label", "bad_line"),
    [
        ("sequence-10", "POST /api/v1/recommendations {lat, lon}"),
        ("sequence-11", "PATCH /api/v1/admin/restaurant-reports/{report_id}"),
        ("activity-me", "GET /api/v1/auth/user/me"),
        ("activity-profile", "PUT /api/v1/users/profile"),
        ("activity-dishes", "POST /api/v1/dishes"),
        ("activity-rules", "POST /api/v1/weather-rules"),
    ],
)
def test_s6_invalid_documented_endpoints_detected(doc_label: str, bad_line: str):
    fastapi_routes = extract_fastapi_routes()
    errors = validate_docs_endpoints({doc_label: bad_line}, fastapi_routes)
    assert len(errors) == 1 and doc_label in errors[0]


def test_s6_wrong_class_attributes_and_service_methods_detected():
    _, orm_class_attrs = extract_orm_schema()
    dto_fields = {name: set(cls.model_fields.keys()) for name, cls in DTO_CLASSES.items()}
    service_methods = extract_service_methods_ast()

    bad_boxes = copy.deepcopy(build_class_boxes())
    bad_boxes["AlgorithmConfig"].attrs.append("+float weather_blend_pct")
    bad_boxes["RestaurantService"].methods.append("+find_nearby(db, lat, lon)")
    bad_boxes["RecommendationService"].methods.append("+recommend_dishes(db, req)")
    bad_boxes["RestaurantCreate"].attrs.append("+str phone_number")
    bad_boxes["RestaurantCreate"].attrs.append("+bool is_active")
    bad_boxes["RestaurantResponse"].attrs.append("+datetime updated_at")

    md_classes = parse_class_diagram_md((SPECS_DIR / "class-diagram.md").read_text(encoding="utf-8"))
    errors = validate_class_diagram_sync(bad_boxes, md_classes, orm_class_attrs, dto_fields, service_methods)
    assert any("weather_blend_pct" in e for e in errors)
    assert any("find_nearby" in e for e in errors)
    assert any("recommend_dishes" in e for e in errors)
    assert any("phone_number" in e for e in errors)
    assert any("RestaurantCreate DTO" in e or "is_active" in e for e in errors)
    assert any("updated_at" in e for e in errors)


def test_s7_duplicate_qa_id_and_legacy_endpoint_detected():
    errors = validate_manual_qa_cases(
        [
            ("TC-API-05", "GET /api/v1/recommendations/contextual"),
            ("TC-API-05", "POST /api/v1/recommendations"),
        ]
    )
    assert any("Trung ID" in e for e in errors)
    assert any("loi thoi" in e for e in errors)


def test_s8_s9_missing_file_and_missing_mermaid_raise_without_side_effect(tmp_path: Path):
    missing_file = tmp_path / "does_not_exist.md"
    with pytest.raises(FileNotFoundError):
        missing_file.read_text(encoding="utf-8")

    no_mermaid = tmp_path / "plain.md"
    no_mermaid.write_text("# Khong co so do", encoding="utf-8")
    with pytest.raises(ValueError):
        extract_mermaid(str(no_mermaid))


def test_s10_s11_validators_are_pure_and_svg_generation_is_deterministic():
    erd_before = build_erd_tables()
    erd_snapshot = copy.deepcopy(erd_before)
    cls_before = build_class_boxes()
    cls_snapshot = copy.deepcopy(cls_before)

    orm_tables, orm_class_attrs = extract_orm_schema()
    dto_fields = {name: set(cls.model_fields.keys()) for name, cls in DTO_CLASSES.items()}
    service_methods = extract_service_methods_ast()
    db_md = (SPECS_DIR / "database.md").read_text(encoding="utf-8")
    cls_md = parse_class_diagram_md((SPECS_DIR / "class-diagram.md").read_text(encoding="utf-8"))

    assert validate_erd_sync(erd_before, orm_tables, db_md) == []
    assert validate_class_diagram_sync(cls_before, cls_md, orm_class_attrs, dto_fields, service_methods) == []
    assert erd_before == erd_snapshot
    assert cls_before == cls_snapshot
    assert generate_erd_svg() == generate_erd_svg()
    assert generate_class_svg() == generate_class_svg()
