from __future__ import annotations

import os
from pathlib import Path

from app import db, main
from app.cli import _configure_db_path, ensure_dev_hmac_key


def test_default_database_path_is_anchored_to_server() -> None:
    expected = Path(db.__file__).resolve().parents[1] / "data" / "trustchain.db"
    assert db.DEFAULT_DB_PATH == expected


def test_database_override_takes_precedence(monkeypatch, tmp_path: Path) -> None:
    default = tmp_path / "server" / "data" / "trustchain.db"
    override = tmp_path / "custom" / "trustchain.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", default)
    monkeypatch.setattr(db, "LEGACY_DB_PATH", tmp_path / "legacy" / "trustchain.db")
    monkeypatch.setattr(db, "DB_PATH", default)
    monkeypatch.setattr(db, "DB_PATH_OVERRIDE", None)
    monkeypatch.setenv("TRUSTCHAIN_DB_PATH", str(override))

    assert db.get_db_path() == override


def test_cli_database_override_beats_environment_path(monkeypatch, tmp_path: Path) -> None:
    environment_path = tmp_path / "environment.db"
    cli_path = tmp_path / "cli.db"
    monkeypatch.setattr(db, "DB_PATH_OVERRIDE", None)
    monkeypatch.setenv("TRUSTCHAIN_DB_PATH", str(environment_path))

    selected = _configure_db_path(tmp_path / ".trustchain", db_override=str(cli_path))

    assert selected == cli_path
    assert db.get_db_path() == cli_path


def test_existing_legacy_database_is_selected_without_copying(monkeypatch, tmp_path: Path) -> None:
    default = tmp_path / "server" / "data" / "trustchain.db"
    legacy = tmp_path / "trustchain-ai" / "data" / "trustchain.db"
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes(b"preserve-existing-database")
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", default)
    monkeypatch.setattr(db, "LEGACY_DB_PATH", legacy)
    monkeypatch.setattr(db, "DB_PATH", default)
    monkeypatch.delenv("TRUSTCHAIN_DB_PATH", raising=False)

    assert db.get_db_path() == legacy
    assert legacy.read_bytes() == b"preserve-existing-database"
    assert not default.exists()


def test_cli_prefers_existing_legacy_database_in_repo(monkeypatch, tmp_path: Path) -> None:
    server = tmp_path / "trustchain" / "server"
    legacy = tmp_path / "trustchain-ai" / "data" / "trustchain.db"
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes(b"preserve-existing-database")
    server.mkdir(parents=True)
    monkeypatch.chdir(server)
    monkeypatch.setattr("app.cli.PROJECT_ROOT", server)
    monkeypatch.setattr("app.cli.LEGACY_DB_PATH", legacy)
    monkeypatch.setattr("app.cli.app_db.DB_PATH", db.DEFAULT_DB_PATH)
    monkeypatch.delenv("TRUSTCHAIN_DB_PATH", raising=False)

    selected = _configure_db_path(tmp_path / ".trustchain")

    assert selected == legacy
    assert legacy.read_bytes() == b"preserve-existing-database"
    assert not (server / "data" / "trustchain.db").exists()


def test_asgi_loader_finds_legacy_env_file(monkeypatch, tmp_path: Path) -> None:
    server_root = tmp_path / "trustchain" / "server"
    legacy_env = tmp_path / "trustchain-ai" / ".env"
    server_root.mkdir(parents=True)
    legacy_env.parent.mkdir(parents=True)
    legacy_env.write_text("TRUSTCHAIN_HMAC_KEY=synthetic-test-key\n", encoding="utf-8")
    monkeypatch.chdir(server_root)
    monkeypatch.setattr(main, "SERVER_ROOT", server_root)
    monkeypatch.setattr(main, "LEGACY_ENV_PATH", legacy_env)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", "placeholder-for-restore")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY", raising=False)

    main._load_dotenv_if_not_testing()

    assert os.environ["TRUSTCHAIN_HMAC_KEY"] == "synthetic-test-key"


def test_cli_loads_legacy_env_key_without_printing_it(monkeypatch, tmp_path: Path) -> None:
    server_root = tmp_path / "trustchain" / "server"
    legacy_env = tmp_path / "trustchain-ai" / ".env"
    server_root.mkdir(parents=True)
    legacy_env.parent.mkdir(parents=True)
    legacy_env.write_text("TRUSTCHAIN_HMAC_KEY=synthetic-test-key\n", encoding="utf-8")
    monkeypatch.chdir(server_root)
    monkeypatch.setattr("app.cli.PROJECT_ROOT", server_root)
    monkeypatch.setattr("app.cli.LEGACY_ENV_PATH", legacy_env)
    monkeypatch.setenv("TRUSTCHAIN_HMAC_KEY", "placeholder-for-restore")
    monkeypatch.delenv("TRUSTCHAIN_HMAC_KEY", raising=False)

    source = ensure_dev_hmac_key(tmp_path / ".trustchain")

    assert source == str(legacy_env)
    assert os.environ["TRUSTCHAIN_HMAC_KEY"] == "synthetic-test-key"
    assert not (tmp_path / ".trustchain" / "hmac.key").exists()
