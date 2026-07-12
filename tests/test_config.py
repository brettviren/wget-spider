from wget_spider.config import load_settings, resolve_db_path


def test_load_settings_empty(tmp_path, monkeypatch):
    monkeypatch.delenv('WGET_SPIDER_DB', raising=False)
    settings = load_settings(tmp_path / "does-not-exist.toml")
    assert settings == {}


def test_load_settings_env_only(tmp_path, monkeypatch):
    monkeypatch.setenv('WGET_SPIDER_DB', '/env/db.sqlite')
    monkeypatch.setenv('WGET_SPIDER_FSCK_LEVEL', '2')
    settings = load_settings(tmp_path / "does-not-exist.toml")
    assert settings == {'db': '/env/db.sqlite', 'fsck': {'level': '2'}}


def test_load_settings_config_file_overrides_env(tmp_path, monkeypatch):
    monkeypatch.setenv('WGET_SPIDER_DB', '/env/db.sqlite')
    monkeypatch.setenv('WGET_SPIDER_FSCK_LEVEL', '2')
    config = tmp_path / "config.toml"
    config.write_text('db = "/file/db.sqlite"\n\n[fsck]\nlevel = 5\nsamples = 9\n')

    settings = load_settings(config)
    assert settings == {
        'db': '/file/db.sqlite',
        'fsck': {'level': 5, 'samples': 9},
    }


def test_resolve_db_path_cli_wins(tmp_path):
    assert resolve_db_path('/cli/db.sqlite', {'db': '/settings/db.sqlite'}) == '/cli/db.sqlite'


def test_resolve_db_path_settings_used_when_no_cli():
    assert resolve_db_path(None, {'db': '/settings/db.sqlite'}) == '/settings/db.sqlite'


def test_resolve_db_path_legacy_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr('wget_spider.config.Path.home', lambda: tmp_path)
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path / 'state'))
    legacy = tmp_path / 'wget-spider.db'
    legacy.touch()

    assert resolve_db_path(None, {}) == str(legacy)


def test_resolve_db_path_xdg_default_when_no_legacy(tmp_path, monkeypatch):
    monkeypatch.setattr('wget_spider.config.Path.home', lambda: tmp_path)
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path / 'state'))

    expected = str(tmp_path / 'state' / 'wget-spider' / 'wget-spider.db')
    assert resolve_db_path(None, {}) == expected
