import logging

import pytest

from wget_spider.log import configure_logging, resolve_log_level, resolve_log_sink_path


def test_resolve_log_level():
    assert resolve_log_level('info') == logging.INFO
    assert resolve_log_level('DEBUG') == logging.DEBUG
    assert resolve_log_level(' Warning ') == logging.WARNING


def test_resolve_log_level_unknown_raises():
    with pytest.raises(ValueError):
        resolve_log_level('bogus')


def test_resolve_log_sink_path():
    assert resolve_log_sink_path('stdout') == '/dev/stdout'
    assert resolve_log_sink_path('/tmp/somewhere.log') == '/tmp/somewhere.log'
    assert resolve_log_sink_path('relative.log') == 'relative.log'


def test_configure_logging_writes_to_file(tmp_path):
    log_file = tmp_path / 'out.log'
    logger = configure_logging(str(log_file), 'debug')
    try:
        logger.debug('hello debug')
        logger.info('hello info')
    finally:
        for h in logger.handlers:
            h.flush()

    content = log_file.read_text()
    assert 'hello debug' in content
    assert 'hello info' in content


def test_configure_logging_respects_level(tmp_path):
    log_file = tmp_path / 'out.log'
    logger = configure_logging(str(log_file), 'warning')
    try:
        logger.info('should not appear')
        logger.warning('should appear')
    finally:
        for h in logger.handlers:
            h.flush()

    content = log_file.read_text()
    assert 'should not appear' not in content
    assert 'should appear' in content
