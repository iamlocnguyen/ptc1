"""Định nghĩa các kiểu dữ liệu nền tảng dùng chung (JSON biên, tham số số/chuỗi, dị ứng)."""

from typing import List, Mapping, Optional, Protocol, Sequence, Union, runtime_checkable
from typing_extensions import NotRequired, TypedDict

# Kiểu giá trị JSON hợp lệ tại biên I/O (dùng thay cho `Any` ở payload ngoài / OSM / raw JSON).
JsonPrimitive = Union[str, int, float, bool, None]
JsonValue = Union[JsonPrimitive, Sequence["JsonValue"], Mapping[str, "JsonValue"]]
JsonObject = Mapping[str, object]
JsonArray = Sequence[object]

# Kiểu đầu vào thô trước khi ép kiểu số hoặc văn bản tại biên hàm chuẩn hóa.
NumericInput = Optional[Union[int, float, str, bool]]
OptionalTextInput = Optional[Union[str, int, float]]


@runtime_checkable
class AllergenRuleProtocol(Protocol):
    """Giao diện chỉ đọc cho một quy tắc dị ứng từ `AllergenRuleSchema` hoặc đối tượng cấu hình."""

    @property
    def name(self) -> str:
        ...

    @property
    def aliases(self) -> Sequence[str]:
        ...

    @property
    def children(self) -> Sequence[str]:
        ...

    @property
    def name_keywords(self) -> Sequence[str]:
        ...

    @property
    def exclude_keywords(self) -> Sequence[str]:
        ...


class AllergenRuleMapping(TypedDict):
    """Dạng từ điển của một quy tắc dị ứng lưu trong cột JSONB `algorithm_configs.allergen_rules`."""

    name: str
    aliases: NotRequired[List[str]]
    children: NotRequired[List[str]]
    name_keywords: NotRequired[List[str]]
    exclude_keywords: NotRequired[List[str]]


# Chấp nhận cả đối tượng Pydantic/ORM lẫn dict JSONB đọc từ DB hoặc constant mặc định.
AllergenRuleInput = Union[AllergenRuleProtocol, AllergenRuleMapping, Mapping[str, object]]
