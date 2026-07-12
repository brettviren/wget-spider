import logging
from datetime import datetime

from wget_spider.db import insert_db, open_db
from wget_spider.fsck import (
    classify,
    group_by_level,
    is_unanimous,
    representative_code,
    run_fsck,
    url_to_base,
)


def test_url_to_base_example_from_spec():
    url = 'http://example.com/level1/level2/file1.ext'
    assert url_to_base(url, 1) == 'http://example.com/level1/'


def test_url_to_base_level_zero():
    url = 'http://example.com/level1/level2/file1.ext'
    assert url_to_base(url, 0) == 'http://example.com/'


def test_url_to_base_level_deeper_than_path():
    url = 'http://example.com/level1/file1.ext'
    assert url_to_base(url, 5) == 'http://example.com/level1/'


def test_url_to_base_root_file():
    url = 'http://example.com/file1.ext'
    assert url_to_base(url, 1) == 'http://example.com/'


def test_group_by_level():
    urls = [
        'http://example.com/a/x.ext',
        'http://example.com/a/y.ext',
        'http://example.com/b/z.ext',
    ]
    bins = group_by_level(urls, 1)
    assert bins == {
        'http://example.com/a/': ['http://example.com/a/x.ext',
                                   'http://example.com/a/y.ext'],
        'http://example.com/b/': ['http://example.com/b/z.ext'],
    }


def test_classify():
    assert classify(200) == 'ok'
    assert classify(304) == 'ok'
    assert classify(404) == 'fail'
    assert classify(500) == 'fail'
    assert classify(None) == 'fail'


def test_is_unanimous():
    assert is_unanimous([200, 200, 304])
    assert is_unanimous([404, 500])
    assert not is_unanimous([200, 404])


def test_representative_code_mode_with_tiebreak():
    assert representative_code([200, 200, 304]) == 200
    # tie -> first occurrence wins
    assert representative_code([200, 404]) == 200
    assert representative_code([404, 200]) == 404


def make_db(tmp_path, urls):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    for url in urls:
        insert_db(cur, dict(url=url, http_code=200))
    conn.commit()
    return conn


def get_codes(conn):
    cur = conn.cursor()
    cur.execute("SELECT url, http_code, check_time FROM urls ORDER BY url")
    return {row[0]: (row[1], row[2]) for row in cur.fetchall()}


NOW = datetime(2024, 1, 1, 12, 0, 0)


def test_run_fsck_grouped_no_samples_marks_whole_bin(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/a/y.ext']
    conn = make_db(tmp_path, urls)

    def checker(check_urls):
        assert check_urls == ['http://example.com/a/']
        return {'http://example.com/a/': 404}

    report = run_fsck(conn, "true", level=1, samples=None,
                       checker=checker, now=lambda: NOW)

    assert report.checked == 1
    assert report.marked == 2
    assert report.warnings == []
    codes = get_codes(conn)
    assert codes['http://example.com/a/x.ext'] == (404, NOW)
    assert codes['http://example.com/a/y.ext'] == (404, NOW)


def test_run_fsck_grouped_samples_unanimous_marks_whole_bin(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/a/y.ext',
            'http://example.com/a/z.ext']
    conn = make_db(tmp_path, urls)
    table = {u: 200 for u in urls}

    def checker(check_urls):
        return {u: table[u] for u in check_urls}

    report = run_fsck(conn, "true", level=1, samples=3,
                       checker=checker, now=lambda: NOW)

    assert report.marked == 3
    assert report.warnings == []
    codes = get_codes(conn)
    assert all(v == (200, NOW) for v in codes.values())


def test_run_fsck_grouped_samples_not_unanimous_leaves_bin_untouched(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/a/y.ext']
    conn = make_db(tmp_path, urls)
    table = {'http://example.com/a/x.ext': 200,
             'http://example.com/a/y.ext': 404}

    def checker(check_urls):
        return {u: table[u] for u in check_urls}

    report = run_fsck(conn, "true", level=1, samples=2,
                       checker=checker, now=lambda: NOW)

    assert report.marked == 0
    assert len(report.warnings) == 1
    assert 'http://example.com/a/' in report.warnings[0]

    codes = get_codes(conn)
    assert codes['http://example.com/a/x.ext'] == (200, None)
    assert codes['http://example.com/a/y.ext'] == (200, None)


def test_run_fsck_exhaustive_marks_each_url_individually(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/b/y.ext']
    conn = make_db(tmp_path, urls)
    table = {'http://example.com/a/x.ext': 200,
             'http://example.com/b/y.ext': 404}

    def checker(check_urls):
        assert sorted(check_urls) == sorted(urls)
        return dict(table)

    report = run_fsck(conn, "true", level=-1, samples=None,
                       checker=checker, now=lambda: NOW)

    assert report.checked == 2
    assert report.marked == 2
    codes = get_codes(conn)
    assert codes['http://example.com/a/x.ext'] == (200, NOW)
    assert codes['http://example.com/b/y.ext'] == (404, NOW)
    assert report.code_counts() == {200: 1, 404: 1}


def test_fsck_report_code_counts_sums_across_actions(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/a/y.ext',
            'http://example.com/b/z.ext']
    conn = make_db(tmp_path, urls)
    table = {'http://example.com/a/x.ext': 200,
             'http://example.com/a/y.ext': 200,
             'http://example.com/b/z.ext': 404}

    def checker(check_urls):
        return dict(table)

    report = run_fsck(conn, "true", level=-1, samples=None,
                       checker=checker, now=lambda: NOW)

    assert report.code_counts() == {200: 2, 404: 1}


def test_run_fsck_no_candidates(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))

    def checker(check_urls):
        raise AssertionError("checker should not be called")

    report = run_fsck(conn, "false", level=1, samples=None,
                       checker=checker, now=lambda: NOW)
    assert report.checked == 0
    assert report.marked == 0
    assert report.warnings == []


def test_run_fsck_dry_run_grouped_leaves_db_untouched(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/a/y.ext']
    conn = make_db(tmp_path, urls)

    def checker(check_urls):
        assert check_urls == ['http://example.com/a/']
        return {'http://example.com/a/': 404}

    report = run_fsck(conn, "true", level=1, samples=None,
                       checker=checker, now=lambda: NOW, dry_run=True)

    assert report.checked == 1
    assert report.marked == 2
    assert len(report.actions) == 1
    assert report.actions[0].base == 'http://example.com/a/'
    assert sorted(report.actions[0].urls) == sorted(urls)
    assert report.actions[0].http_code == 404

    # db is untouched: still the original sentinel http_code=200, no check_time
    codes = get_codes(conn)
    assert codes['http://example.com/a/x.ext'] == (200, None)
    assert codes['http://example.com/a/y.ext'] == (200, None)


def test_run_fsck_dry_run_exhaustive_leaves_db_untouched(tmp_path):
    urls = ['http://example.com/a/x.ext', 'http://example.com/b/y.ext']
    conn = make_db(tmp_path, urls)
    table = {'http://example.com/a/x.ext': 200,
             'http://example.com/b/y.ext': 404}

    def checker(check_urls):
        return dict(table)

    report = run_fsck(conn, "true", level=-1, samples=None,
                       checker=checker, now=lambda: NOW, dry_run=True)

    assert report.checked == 2
    assert report.marked == 2
    actions_by_code = {a.http_code: a.urls for a in report.actions}
    assert actions_by_code[200] == ['http://example.com/a/x.ext']
    assert actions_by_code[404] == ['http://example.com/b/y.ext']

    codes = get_codes(conn)
    assert codes['http://example.com/a/x.ext'] == (200, None)
    assert codes['http://example.com/b/y.ext'] == (200, None)


def test_run_fsck_logs_debug_messages_grouped(tmp_path, caplog):
    urls = ['http://example.com/a/x.ext']
    conn = make_db(tmp_path, urls)

    def checker(check_urls):
        return {u: 200 for u in check_urls}

    with caplog.at_level(logging.DEBUG, logger='wget_spider.fsck'):
        run_fsck(conn, "true", level=1, samples=None,
                 checker=checker, now=lambda: NOW)

    messages = [r.message for r in caplog.records]
    assert any('collecting candidate urls from db' in m for m in messages)
    assert any('collected 1 candidate urls' in m for m in messages)
    assert any('beginning checks' in m for m in messages)
    assert any('checking base url http://example.com/a/' in m for m in messages)


def test_run_fsck_logs_debug_messages_exhaustive(tmp_path, caplog):
    urls = ['http://example.com/a/x.ext']
    conn = make_db(tmp_path, urls)

    def checker(check_urls):
        return {u: 200 for u in check_urls}

    with caplog.at_level(logging.DEBUG, logger='wget_spider.fsck'):
        run_fsck(conn, "true", level=-1, samples=None,
                 checker=checker, now=lambda: NOW)

    messages = [r.message for r in caplog.records]
    assert any('checking 1 urls (exhaustive)' in m for m in messages)
