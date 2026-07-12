from datetime import datetime

from wget_spider.db import insert_db, load_db, mark_urls, open_db, row_to_dict, url_host, vacuum


def test_open_db_creates_table(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM urls")
    assert cur.fetchone()[0] == 0
    conn.close()


def test_url_host():
    assert url_host('http://example.com/a/b.ext') == 'example.com'
    assert url_host('https://example.com:8080/x') == 'example.com'
    assert url_host(None) is None


def test_host_sql_function_registered(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    insert_db(cur, dict(url='http://a.example.com/x'))
    insert_db(cur, dict(url='http://b.example.com/y'))
    insert_db(cur, dict(url='http://a.example.com/z'))
    conn.commit()

    cur.execute("SELECT DISTINCT host(url) FROM urls ORDER BY 1")
    assert [row[0] for row in cur.fetchall()] == ['a.example.com', 'b.example.com']
    conn.close()


def test_insert_and_load(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    log = [
        dict(url='http://example.com/a', check_time=datetime(2020, 1, 1),
             http_code=200),
        dict(url='http://example.com/b', check_time=datetime(2020, 1, 1),
             http_code=404),
    ]
    load_db(conn, log)
    conn.commit()

    cur = conn.cursor()
    cur.execute("SELECT * FROM urls ORDER BY url")
    rows = [row_to_dict(cur, row) for row in cur.fetchall()]
    assert [r['url'] for r in rows] == ['http://example.com/a', 'http://example.com/b']
    assert rows[0]['http_code'] == 200
    assert rows[1]['http_code'] == 404
    conn.close()


def test_insert_db_upserts_by_url(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    insert_db(cur, dict(url='http://example.com/a', http_code=200))
    insert_db(cur, dict(url='http://example.com/a', http_code=500))
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM urls")
    assert cur.fetchone()[0] == 1
    cur.execute("SELECT http_code FROM urls WHERE url = ?", ('http://example.com/a',))
    assert cur.fetchone()[0] == 500
    conn.close()


def test_mark_urls(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    insert_db(cur, dict(url='http://example.com/a', http_code=200))
    insert_db(cur, dict(url='http://example.com/b', http_code=200))
    conn.commit()

    ts = datetime(2024, 1, 1, 12, 0, 0)
    mark_urls(conn, [('http://example.com/a', 404, ts)])

    cur.execute("SELECT http_code, check_time FROM urls WHERE url = ?",
                ('http://example.com/a',))
    code, check_time = cur.fetchone()
    assert code == 404
    assert check_time == ts

    cur.execute("SELECT http_code FROM urls WHERE url = ?", ('http://example.com/b',))
    assert cur.fetchone()[0] == 200
    conn.close()


def test_vacuum_reclaims_space_after_delete(tmp_path):
    dbfile = tmp_path / "test.db"
    conn = open_db(str(dbfile))
    cur = conn.cursor()
    for i in range(500):
        insert_db(cur, dict(url=f'http://example.com/{i}',
                             content_type='text/plain' * 20))
    conn.commit()

    cur.execute("DELETE FROM urls")
    size_before = dbfile.stat().st_size

    vacuum(conn)

    assert dbfile.stat().st_size < size_before
    cur.execute("SELECT COUNT(*) FROM urls")
    assert cur.fetchone()[0] == 0
    conn.close()


def test_vacuum_is_a_no_op_on_row_data(tmp_path):
    conn = open_db(str(tmp_path / "test.db"))
    cur = conn.cursor()
    insert_db(cur, dict(url='http://example.com/a', http_code=200))
    conn.commit()

    vacuum(conn)

    cur.execute("SELECT url, http_code FROM urls")
    assert cur.fetchall() == [('http://example.com/a', 200)]
    conn.close()
