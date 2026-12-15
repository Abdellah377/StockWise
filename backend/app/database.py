from __future__ import annotations

import ssl
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.configuration import settings

Base = declarative_base()


def _default_ca_file() -> str:
    paths = ssl.get_default_verify_paths()
    for candidate in (paths.cafile, paths.openssl_cafile):
        if candidate and Path(candidate).is_file():
            return candidate
    raise RuntimeError(
        "No system CA bundle was found. Set DATABASE_SSL_CA to a trusted PEM bundle."
    )


def database_engine_options(database_url: str) -> dict:
    """Return portable SQLAlchemy options without putting credentials in code."""
    backend = make_url(database_url).get_backend_name()
    options: dict = {"pool_pre_ping": True, "future": True}
    if backend == "sqlite":
        options["connect_args"] = {"check_same_thread": False}
        return options

    options.update(
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_recycle=settings.database_pool_recycle_seconds,
    )
    if backend != "mysql":
        return options

    connect_args: dict = {
        "charset": "utf8mb4",
        "connect_timeout": settings.database_connect_timeout_seconds,
        "read_timeout": settings.database_read_timeout_seconds,
        "write_timeout": settings.database_write_timeout_seconds,
    }
    ssl_mode = settings.database_ssl_mode
    if ssl_mode == "required":
        connect_args["ssl"] = {"check_hostname": False, "verify_mode": False}
    elif ssl_mode in {"verify_ca", "verify_identity"}:
        ca_file = settings.database_ssl_ca.strip() or _default_ca_file()
        if not Path(ca_file).is_file():
            raise RuntimeError(f"DATABASE_SSL_CA does not exist: {ca_file}")
        connect_args.update(
            ssl_ca=ca_file,
            ssl_verify_cert=True,
            ssl_verify_identity=ssl_mode == "verify_identity",
        )
    options["connect_args"] = connect_args
    return options


engine = create_engine(settings.database_url, **database_engine_options(settings.database_url))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def check_database_connection() -> None:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - real DB connectivity check
        raise RuntimeError(
            "Database connection failed. Verify DATABASE_URL, network access, TLS settings, and credentials."
        ) from exc


def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    check_database_connection()
    url = make_url(settings.database_url)
    if url.get_backend_name() == "sqlite" and settings.app_env.lower() in {"development", "testing"}:
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
