import json

import pytest

ODOO_ENV_KEYS = (
    "ODOO_URL",
    "ODOO_DB",
    "ODOO_USERNAME",
    "ODOO_PASSWORD",
    "ODOO_TRANSPORT",
    "ODOO_API_KEY",
    "ODOO_JSON2_DATABASE_HEADER",
)


def clear_odoo_env(monkeypatch):
    for key in ODOO_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_load_config_returns_environment_values_when_complete(
    monkeypatch, tmp_path, odoo_client_module
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ODOO_URL", "https://odoo.example.test")
    monkeypatch.setenv("ODOO_DB", "prod")
    monkeypatch.setenv("ODOO_USERNAME", "api-user")
    monkeypatch.setenv("ODOO_PASSWORD", "secret")

    assert odoo_client_module.load_config() == {
        "url": "https://odoo.example.test",
        "db": "prod",
        "username": "api-user",
        "password": "secret",
    }


def test_load_config_includes_optional_json2_environment_values(
    monkeypatch, tmp_path, odoo_client_module
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ODOO_URL", "https://odoo.example.test")
    monkeypatch.setenv("ODOO_DB", "prod")
    monkeypatch.setenv("ODOO_USERNAME", "api-user")
    monkeypatch.setenv("ODOO_PASSWORD", "legacy-password")
    monkeypatch.setenv("ODOO_TRANSPORT", "json2")
    monkeypatch.setenv("ODOO_API_KEY", "api-key")
    monkeypatch.setenv("ODOO_JSON2_DATABASE_HEADER", "0")

    assert odoo_client_module.load_config() == {
        "url": "https://odoo.example.test",
        "db": "prod",
        "username": "api-user",
        "password": "legacy-password",
        "transport": "json2",
        "api_key": "api-key",
        "json2_database_header": "0",
    }


def test_get_odoo_client_defaults_json2_database_header_on(monkeypatch, odoo_client_module):
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setenv("ODOO_URL", "https://odoo.example.test")
    monkeypatch.setenv("ODOO_DB", "prod")
    monkeypatch.setenv("ODOO_USERNAME", "api-user")
    monkeypatch.setenv("ODOO_PASSWORD", "legacy-password")
    monkeypatch.setenv("ODOO_TRANSPORT", "json2")
    monkeypatch.setenv("ODOO_API_KEY", "api-key")
    monkeypatch.setattr(odoo_client_module, "OdooClient", FakeClient)

    odoo_client_module.get_odoo_client()

    assert captured["json2_database_header"] is True


def test_get_odoo_client_allows_json2_database_header_opt_out(
    monkeypatch, odoo_client_module
):
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setenv("ODOO_URL", "https://odoo.example.test")
    monkeypatch.setenv("ODOO_DB", "prod")
    monkeypatch.setenv("ODOO_USERNAME", "api-user")
    monkeypatch.setenv("ODOO_PASSWORD", "legacy-password")
    monkeypatch.setenv("ODOO_TRANSPORT", "json2")
    monkeypatch.setenv("ODOO_API_KEY", "api-key")
    monkeypatch.setenv("ODOO_JSON2_DATABASE_HEADER", "false")
    monkeypatch.setattr(odoo_client_module, "OdooClient", FakeClient)

    odoo_client_module.get_odoo_client()

    assert captured["json2_database_header"] is False


def test_load_config_returns_local_config_file_when_environment_missing(
    monkeypatch, tmp_path, odoo_client_module
):
    clear_odoo_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    config = {
        "url": "http://localhost:8069",
        "db": "dev",
        "username": "demo",
        "password": "demo",
    }
    (tmp_path / "odoo_config.json").write_text(json.dumps(config))

    assert odoo_client_module.load_config() == config


def test_load_config_raises_when_no_environment_or_config_file(
    monkeypatch, tmp_path, odoo_client_module
):
    clear_odoo_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("os.path.expanduser", lambda path: str(tmp_path / path))

    with pytest.raises(FileNotFoundError):
        odoo_client_module.load_config()


# --- Multi-server profile tests ---


def test_load_profiles_returns_none_for_single_server_config(odoo_client_module):
    config = {"url": "http://localhost:8069", "db": "dev", "username": "admin", "password": "admin"}
    assert odoo_client_module.load_profiles(config) is None


def test_load_profiles_returns_none_when_no_servers_key(odoo_client_module):
    config = {"url": "http://localhost:8069", "db": "dev", "username": "admin", "password": "admin", "transport": "xmlrpc"}
    assert odoo_client_module.load_profiles(config) is None


def test_load_profiles_parses_multi_server_config(odoo_client_module):
    config = {
        "servers": {
            "local": {"url": "http://localhost:8069", "db": "dev", "username": "admin", "password": "admin"},
            "staging": {"url": "https://staging.example.com", "db": "staging", "username": "api", "api_key": "key-1", "transport": "json2", "readonly": True},
        },
        "default_server": "local",
    }
    profiles, default = odoo_client_module.load_profiles(config)
    assert default == "local"
    assert set(profiles.keys()) == {"local", "staging"}
    assert profiles["staging"]["readonly"] is True


def test_load_profiles_default_falls_back_to_first_alphabetically(odoo_client_module):
    config = {
        "servers": {
            "zebra": {"url": "http://z", "db": "z", "username": "z", "password": "z"},
            "alpha": {"url": "http://a", "db": "a", "username": "a", "password": "a"},
        },
    }
    _, default = odoo_client_module.load_profiles(config)
    assert default == "alpha"


def test_load_profiles_env_var_overrides_config_default(monkeypatch, odoo_client_module):
    monkeypatch.setenv("ODOO_DEFAULT_SERVER", "staging")
    config = {
        "servers": {
            "local": {"url": "http://localhost:8069", "db": "dev", "username": "admin", "password": "admin"},
            "staging": {"url": "https://staging.example.com", "db": "staging", "username": "api", "api_key": "key-1"},
        },
        "default_server": "local",
    }
    _, default = odoo_client_module.load_profiles(config)
    assert default == "staging"


def test_load_profiles_raises_on_empty_servers(odoo_client_module):
    with pytest.raises(ValueError, match="empty"):
        odoo_client_module.load_profiles({"servers": {}})


def test_load_profiles_raises_on_missing_required_fields(odoo_client_module):
    config = {"servers": {"bad": {"url": "http://x"}}}
    with pytest.raises(ValueError, match="missing required fields"):
        odoo_client_module.load_profiles(config)


def test_load_profiles_raises_on_missing_auth(odoo_client_module):
    config = {"servers": {"bad": {"url": "http://x", "db": "x", "username": "x"}}}
    with pytest.raises(ValueError, match="password.*api_key"):
        odoo_client_module.load_profiles(config)


def test_load_profiles_raises_on_invalid_default_server(odoo_client_module):
    config = {
        "servers": {"local": {"url": "http://x", "db": "x", "username": "x", "password": "x"}},
        "default_server": "nonexistent",
    }
    with pytest.raises(ValueError, match="nonexistent.*not found"):
        odoo_client_module.load_profiles(config)