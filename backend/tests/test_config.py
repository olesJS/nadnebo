import pytest

from app.config import Settings


def test_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_EXPIRE_DAYS", "3")
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h:5432/d")

    settings = Settings(_env_file=None)

    assert settings.jwt_expire_days == 3
    assert settings.scheduler_enabled is False
    assert settings.database_url == "postgresql+psycopg://u:p@h:5432/d"


def test_settings_read_from_env_file(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_EXPIRE_DAYS", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("JWT_EXPIRE_DAYS=5\n")

    assert Settings(_env_file=env_file).jwt_expire_days == 5
