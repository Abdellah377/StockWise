from app import database
from app.core.configuration import settings


def test_sqlite_engine_options_do_not_apply_queue_pool_settings():
    options = database.database_engine_options("sqlite:///./example.db")

    assert options["pool_pre_ping"] is True
    assert options["connect_args"] == {"check_same_thread": False}
    assert "pool_size" not in options


def test_mysql_engine_options_include_pooling_and_timeouts(monkeypatch):
    monkeypatch.setattr(settings, "database_ssl_mode", "disabled")

    options = database.database_engine_options("mysql+pymysql://user:password@mysql/stockwise")

    assert options["pool_pre_ping"] is True
    assert options["pool_size"] == settings.database_pool_size
    assert options["max_overflow"] == settings.database_max_overflow
    assert options["pool_recycle"] == settings.database_pool_recycle_seconds
    assert options["connect_args"]["charset"] == "utf8mb4"
    assert options["connect_args"]["connect_timeout"] == settings.database_connect_timeout_seconds
    assert "ssl" not in options["connect_args"]


def test_mysql_verify_identity_requires_and_uses_a_ca_file(monkeypatch, tmp_path):
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("test certificate placeholder", encoding="utf-8")
    monkeypatch.setattr(settings, "database_ssl_mode", "verify_identity")
    monkeypatch.setattr(settings, "database_ssl_ca", str(ca_file))

    options = database.database_engine_options("mysql+pymysql://user:password@mysql/stockwise")

    assert options["connect_args"]["ssl_ca"] == str(ca_file)
    assert options["connect_args"]["ssl_verify_cert"] is True
    assert options["connect_args"]["ssl_verify_identity"] is True


def test_production_startup_never_creates_sqlite_tables(monkeypatch):
    called = False

    def create_all(*args, **kwargs):
        nonlocal called
        called = True

    monkeypatch.setattr(database, "check_database_connection", lambda: None)
    monkeypatch.setattr(database.Base.metadata, "create_all", create_all)
    monkeypatch.setattr(settings, "database_url", "sqlite:///./production.db")
    monkeypatch.setattr(settings, "app_env", "production")

    database.init_db()

    assert called is False
