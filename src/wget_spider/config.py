'''XDG-based locations and layered (env vars -> config file) settings.

Precedence, highest to lowest: command line options > config.toml >
environment variables > hardcoded defaults. The command line layer is
applied by the caller (click fills in a parameter from its default_map
entry here only when not given explicitly on the command line).
'''
import os
import tomllib
from pathlib import Path

APP_NAME = 'wget-spider'

# (nested settings path) -> environment variable name
ENV_VARS = {
    ('db',): 'WGET_SPIDER_DB',
    ('log_sink',): 'WGET_SPIDER_LOG_SINK',
    ('log_level',): 'WGET_SPIDER_LOG_LEVEL',
    ('spider', 'wait_time'): 'WGET_SPIDER_SPIDER_WAIT_TIME',
    ('download', 'wait_time'): 'WGET_SPIDER_DOWNLOAD_WAIT_TIME',
    ('fsck', 'level'): 'WGET_SPIDER_FSCK_LEVEL',
    ('fsck', 'samples'): 'WGET_SPIDER_FSCK_SAMPLES',
    ('fsck', 'wait_time'): 'WGET_SPIDER_FSCK_WAIT_TIME',
    ('fsck', 'timeout'): 'WGET_SPIDER_FSCK_TIMEOUT',
    ('fsck', 'tries'): 'WGET_SPIDER_FSCK_TRIES',
}


def _xdg_dir(env_var, fallback_relative):
    base = os.environ.get(env_var)
    if base:
        return Path(base)
    return Path.home() / fallback_relative


def config_home():
    return _xdg_dir('XDG_CONFIG_HOME', '.config')


def state_home():
    return _xdg_dir('XDG_STATE_HOME', '.local/state')


def cache_home():
    return _xdg_dir('XDG_CACHE_HOME', '.cache')


def default_config_path():
    return config_home() / APP_NAME / 'config.toml'


def default_db_path():
    return state_home() / APP_NAME / f'{APP_NAME}.db'


def default_cache_dir():
    return cache_home() / APP_NAME


def _get_path(d, path):
    for key in path:
        if not isinstance(d, dict) or key not in d:
            return None
        d = d[key]
    return d


def _set_path(d, path, value):
    for key in path[:-1]:
        d = d.setdefault(key, {})
    d[path[-1]] = value


def load_config_file(path):
    '''Parse a config.toml. Returns {} if path is None or doesn't exist.'''
    if path is None or not Path(path).exists():
        return {}
    with open(path, 'rb') as fp:
        return tomllib.load(fp)


def load_settings(config_path=None):
    '''Layer environment variables under an optional config.toml.

    config_path=None means use default_config_path() if it exists.
    Returns a nested dict, e.g. {"db": ..., "fsck": {"level": ...}},
    containing only keys actually set by the environment or config
    file (nothing here represents "no opinion").
    '''
    settings = {}
    for path, envvar in ENV_VARS.items():
        raw = os.environ.get(envvar)
        if raw is not None:
            _set_path(settings, path, raw)

    if config_path is None:
        config_path = default_config_path()
    file_config = load_config_file(config_path)
    for path in ENV_VARS:
        value = _get_path(file_config, path)
        if value is not None:
            _set_path(settings, path, value)  # config file overrides env

    return settings


def resolve_db_path(cli_value, settings):
    '''Apply the db path precedence: CLI > settings (config/env) > default.

    Falls back to a pre-XDG ~/wget-spider.db if it exists and the XDG
    default location does not, so existing databases aren't orphaned
    by the switch to XDG state paths.
    '''
    if cli_value is not None:
        return str(cli_value)

    value = settings.get('db')
    if value is not None:
        return str(value)

    xdg_default = default_db_path()
    legacy = Path.home() / 'wget-spider.db'
    if not xdg_default.exists() and legacy.exists():
        return str(legacy)
    return str(xdg_default)


def resolve_setting(cli_value, settings, key, default):
    '''Apply the standard precedence for a top-level setting: CLI >
    settings (config/env) > default.'''
    if cli_value is not None:
        return cli_value
    value = settings.get(key)
    if value is not None:
        return value
    return default
