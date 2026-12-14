"""Dialect-portable SQLAlchemy column types for PostgreSQL/PostGIS and SQLite tests."""

from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import JSON, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator

# Portable JSONB: native JSONB on PostgreSQL, standard JSON on SQLite.
JSONBType = JSON().with_variant(JSONB(), "postgresql")


class SpatialGeography(TypeDecorator[str]):
    """Store PostGIS GEOGRAPHY on PostgreSQL and WKT text on SQLite for isolated tests."""

    impl = Text
    cache_ok = True

    def __init__(self, geometry_type: str = "POINT", srid: int = 4326) -> None:
        super().__init__()
        self.geometry_type = geometry_type
        self.srid = srid

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(
                Geography(geometry_type=self.geometry_type, srid=self.srid)
            )
        return dialect.type_descriptor(Text())

