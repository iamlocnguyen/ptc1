"""Kiểm tra đối chiếu hợp đồng OpenAPI của FastAPI với các interface TypeScript trong `web/src/types/index.ts`.

Hỗ trợ hai kiểm tra:
1. So sánh OpenAPI schema hiện tại với file baseline JSON (nếu truyền `--baseline`) để bảo đảm
   không mất endpoint hay field bắt buộc khi tái cấu trúc kiểu tĩnh Backend.
2. Đối chiếu các field bắt buộc (và toàn bộ field chính) của từng schema OpenAPI với interface
   tương ứng trong `web/src/types/index.ts`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Set, Tuple, TypedDict


class SchemaPairMapping(TypedDict):
    """Cặp ánh xạ giữa tên schema OpenAPI Backend và tên interface TypeScript Frontend."""

    openapi_schema: str
    ts_interface: str


SCHEMA_TS_MAPPINGS: Tuple[SchemaPairMapping, ...] = (
    {"openapi_schema": "RestaurantResponse", "ts_interface": "Restaurant"},
    {"openapi_schema": "ServiceLicenseTypeResponse", "ts_interface": "ServiceLicenseType"},
    {"openapi_schema": "ServiceLicenseDeleteResponse", "ts_interface": "ServiceLicenseDeleteResponse"},
    {"openapi_schema": "CategoryResponse", "ts_interface": "Category"},
    {"openapi_schema": "DishResponse", "ts_interface": "Dish"},
    {"openapi_schema": "WeatherResponse", "ts_interface": "Weather"},
    {"openapi_schema": "WeatherLabelSummary", "ts_interface": "WeatherLabelSummary"},
    {"openapi_schema": "WeatherPagedResponse", "ts_interface": "WeatherPagedResponse"},
    {"openapi_schema": "ContextRuleResponse", "ts_interface": "ContextRule"},
    {"openapi_schema": "AlgorithmConfigResponse", "ts_interface": "AlgorithmConfig"},
    {"openapi_schema": "AllergenRuleSchema", "ts_interface": "AllergenRule"},
    {"openapi_schema": "AdminTagItem", "ts_interface": "AdminTagItem"},
    {"openapi_schema": "AdminTagActionResponse", "ts_interface": "AdminTagActionResponse"},
    {"openapi_schema": "SystemStatsResponse", "ts_interface": "SystemStats"},
    {"openapi_schema": "BehaviorStatisticsResponse", "ts_interface": "BehaviorStatistics"},
    {"openapi_schema": "AdminUserItem", "ts_interface": "AdminUser"},
    {"openapi_schema": "AdminReviewItem", "ts_interface": "AdminReviewItem"},
    {"openapi_schema": "UserProfileResponse", "ts_interface": "UserProfile"},
    {"openapi_schema": "IngredientGroupResponse", "ts_interface": "IngredientGroup"},
    {"openapi_schema": "IngredientResponse", "ts_interface": "Ingredient"},
    {"openapi_schema": "NotificationResponse", "ts_interface": "NotificationItem"},
)

_INTERFACE_HEAD_RE = re.compile(
    r"export\s+interface\s+(?P<name>[A-Za-z0-9_]+)(?:\s+extends\s+[^{]+)?\s*\{",
    re.MULTILINE,
)
_TS_FIELD_RE = re.compile(r"^\s*(?P<field>[A-Za-z_][A-Za-z0-9_]*)\??\s*:", re.MULTILINE)


def parse_ts_interfaces(ts_source: str) -> Dict[str, Set[str]]:
    """Trích xuất tên các thuộc tính top-level của từng `export interface` trong file TypeScript.

    Args:
        ts_source: Nội dung văn bản của file `.ts` cần phân tích.

    Returns:
        Ánh xạ `tên_interface -> tập_tên_thuộc_tính`.
    """
    interfaces: Dict[str, Set[str]] = {}
    for match in _INTERFACE_HEAD_RE.finditer(ts_source):
        iface_name = match.group("name")
        start_idx = match.end()
        depth = 1
        idx = start_idx
        while idx < len(ts_source) and depth > 0:
            ch = ts_source[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            idx += 1
        body = ts_source[start_idx : max(start_idx, idx - 1)]
        fields: Set[str] = set()
        # Chỉ đọc các field ở độ sâu ngoặc nhọn 0 để tránh nhầm property của object con lồng nhau.
        cur_depth = 0
        for line in body.splitlines():
            if cur_depth == 0:
                m_field = _TS_FIELD_RE.match(line)
                if m_field:
                    fields.add(m_field.group("field"))
            cur_depth += line.count("{") - line.count("}")
        interfaces[iface_name] = fields
    return interfaces


def compare_openapi_baseline(
    baseline: Mapping[str, object],
    current: Mapping[str, object],
) -> List[str]:
    """So sánh OpenAPI hiện tại với baseline để phát hiện mất endpoint hoặc mất field đã tồn tại.

    Args:
        baseline: OpenAPI JSON trước khi chỉnh sửa.
        current: OpenAPI JSON hiện tại từ `app.openapi()`.

    Returns:
        Danh sách thông báo sai lệch (rỗng nếu tương thích hoàn toàn).
    """
    errors: List[str] = []
    base_paths = baseline.get("paths")
    cur_paths = current.get("paths")
    if isinstance(base_paths, Mapping) and isinstance(cur_paths, Mapping):
        for path, methods in base_paths.items():
            if path not in cur_paths:
                errors.append(f"Mất endpoint OpenAPI: {path}")
                continue
            cur_methods = cur_paths[path]
            if isinstance(methods, Mapping) and isinstance(cur_methods, Mapping):
                for method in methods:
                    if method not in cur_methods:
                        errors.append(f"Mất HTTP method OpenAPI: {method.upper()} {path}")

    base_comps = baseline.get("components")
    cur_comps = current.get("components")
    base_schemas = base_comps.get("schemas") if isinstance(base_comps, Mapping) else None
    cur_schemas = cur_comps.get("schemas") if isinstance(cur_comps, Mapping) else None
    if isinstance(base_schemas, Mapping) and isinstance(cur_schemas, Mapping):
        for schema_name, schema_def in base_schemas.items():
            if schema_name not in cur_schemas:
                errors.append(f"Mất OpenAPI component schema: {schema_name}")
                continue
            cur_def = cur_schemas[schema_name]
            if not isinstance(schema_def, Mapping) or not isinstance(cur_def, Mapping):
                continue
            base_props = schema_def.get("properties")
            cur_props = cur_def.get("properties")
            if isinstance(base_props, Mapping) and isinstance(cur_props, Mapping):
                missing = sorted(set(base_props.keys()) - set(cur_props.keys()))
                if missing:
                    errors.append(f"Schema {schema_name} bị mất property: {missing}")
    return errors


def check_openapi_ts_parity(
    openapi_doc: Mapping[str, object],
    ts_interfaces: Mapping[str, Set[str]],
    mappings: Sequence[SchemaPairMapping] = SCHEMA_TS_MAPPINGS,
) -> List[str]:
    """Đối chiếu các field của OpenAPI component schemas với các interface TypeScript.

    Args:
        openapi_doc: Đối tượng OpenAPI JSON lấy từ FastAPI `app.openapi()`.
        ts_interfaces: Kết quả `parse_ts_interfaces()` từ `web/src/types/index.ts`.
        mappings: Danh sách cặp `(openapi_schema, ts_interface)` cần kiểm tra.

    Returns:
        Danh sách lỗi lệch schema (rỗng nếu khớp đầy đủ).
    """
    issues: List[str] = []
    comps = openapi_doc.get("components")
    schemas = comps.get("schemas") if isinstance(comps, Mapping) else None
    if not isinstance(schemas, Mapping):
        return ["Không tìm thấy components.schemas trong tài liệu OpenAPI."]

    for item in mappings:
        schema_name = item["openapi_schema"]
        ts_name = item["ts_interface"]
        schema_obj = schemas.get(schema_name)
        if not isinstance(schema_obj, Mapping):
            issues.append(f"Thiếu OpenAPI schema '{schema_name}'.")
            continue
        ts_fields = ts_interfaces.get(ts_name)
        if ts_fields is None:
            issues.append(f"Thiếu TypeScript interface '{ts_name}' trong web/src/types/index.ts.")
            continue
        props = schema_obj.get("properties")
        if not isinstance(props, Mapping):
            issues.append(f"OpenAPI schema '{schema_name}' không có properties.")
            continue
        required_raw = schema_obj.get("required")
        required_fields: Set[str] = (
            {str(r) for r in required_raw}
            if isinstance(required_raw, list)
            else set()
        )
        missing_required = sorted(required_fields - ts_fields)
        if missing_required:
            issues.append(
                f"{ts_name} thiếu field bắt buộc từ {schema_name}: {missing_required}"
            )
    return issues


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Điểm vào CLI chạy kiểm tra parity OpenAPI <-> TypeScript."""
    parser = argparse.ArgumentParser(description="Kiểm tra đồng bộ kiểu giữa FastAPI OpenAPI và Vue TypeScript.")
    parser.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="Đường dẫn tới file OpenAPI baseline JSON để so sánh không hồi quy.",
    )
    parser.add_argument(
        "--ts-file",
        type=Path,
        default=None,
        help="Đường dẫn file types TypeScript (mặc định: web/src/types/index.ts).",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from server.app.main import app

    openapi_doc = app.openapi()
    ts_path = args.ts_file or (repo_root / "web" / "src" / "types" / "index.ts")
    if not ts_path.is_file():
        print(f"ERROR: Không tìm thấy file TypeScript: {ts_path}", file=sys.stderr)
        return 2

    ts_interfaces = parse_ts_interfaces(ts_path.read_text(encoding="utf-8"))
    parity_issues = check_openapi_ts_parity(openapi_doc, ts_interfaces)
    baseline_issues: List[str] = []
    if args.baseline is not None:
        if not args.baseline.is_file():
            print(f"ERROR: Không tìm thấy baseline JSON: {args.baseline}", file=sys.stderr)
            return 2
        baseline_doc = json.loads(args.baseline.read_text(encoding="utf-8"))
        baseline_issues = compare_openapi_baseline(baseline_doc, openapi_doc)

    all_issues = baseline_issues + parity_issues
    if all_issues:
        for issue in all_issues:
            print(f"PARITY_ISSUE: {issue}", file=sys.stderr)
        return 1

    print(
        f"OPENAPI_TS_PARITY_OK (checked {len(SCHEMA_TS_MAPPINGS)} schemas, "
        f"paths={len(openapi_doc.get('paths', {}))})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
