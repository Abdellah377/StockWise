from sqlalchemy import DateTime, Float
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.dialects.mysql import DOUBLE as MySQLDouble


def database_datetime():
    """Use microsecond-capable timestamps on MySQL without changing SQLite."""
    return DateTime().with_variant(MySQLDateTime(fsp=6), "mysql")


def database_float():
    """Preserve SQLite double precision and return Python floats on MySQL."""
    return Float(precision=53, asdecimal=False).with_variant(
        MySQLDouble(asdecimal=False), "mysql"
    )
