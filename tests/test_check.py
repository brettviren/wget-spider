from wget_spider.check import DEFAULT_TIMEOUT, DEFAULT_TRIES, build_check_cmd


def test_build_check_cmd_includes_timeout():
    cmd = build_check_cmd(['http://example.com/a'], wait_time=1.0,
                           timeout=5.0, tries=1, logfile='/tmp/x.log')
    assert '--timeout=5.0' in cmd


def test_build_check_cmd_includes_tries():
    cmd = build_check_cmd(['http://example.com/a'], wait_time=1.0,
                           timeout=5.0, tries=3, logfile='/tmp/x.log')
    assert '--tries=3' in cmd


def test_build_check_cmd_default_constants():
    assert DEFAULT_TIMEOUT == 5.0
    assert DEFAULT_TRIES == 1


def test_build_check_cmd_includes_all_urls():
    urls = ['http://example.com/a', 'http://example.com/b']
    cmd = build_check_cmd(urls, wait_time=1.0, timeout=5.0, tries=1, logfile='/tmp/x.log')
    assert cmd[-2:] == urls
