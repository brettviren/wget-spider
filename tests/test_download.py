from wget_spider.db import insert_db, open_db
from wget_spider.download import build_download_cmd, download_urls, select_urls


def test_build_download_cmd_includes_wait_and_input_file():
    cmd = build_download_cmd(wait_time=2.5)
    assert '--input-file=-' in cmd
    assert '--wait=2.5' in cmd
    assert '--random-wait' in cmd


def test_select_urls(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    insert_db(cur, dict(url='http://example.com/a', http_code=200))
    insert_db(cur, dict(url='http://example.com/b', http_code=404))
    conn.commit()

    assert select_urls(conn, "true") == ['http://example.com/a', 'http://example.com/b']
    assert select_urls(conn, "http_code = 200") == ['http://example.com/a']
    assert select_urls(conn, "http_code = 500") == []


def test_download_urls_empty_list_is_a_no_op():
    assert download_urls([]) is None
