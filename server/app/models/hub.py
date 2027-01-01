"""ORM model for `hubs` (Table 3.53)."""
from typing import Optional

from geoalchemy2 import Geography
from sqlalchemy import BigInteger, Column, Identity, String
from sqlmodel import Field

from server.app.dbs.base import Base


class Hub(Base, table=True):
    """Reference landmark hubs (e.g., Giảng đường Nguyễn Đăng, HVNN)."""

    __tablename__ = "hubs"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(32), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False),
    )
    location: object = Field(
        sa_column=Column(
            Geography(geometry_type="POINT", srid=4326, spatial_index=True),
            nullable=False,
        ),
    )
