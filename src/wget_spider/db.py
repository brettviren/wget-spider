'''Sqlite database access for the urls table.'''
import os
import re
import time
import sqlite3
from pathlib import Path
from urllib.parse import urlparse


def url_host(url):
    '''Return url's hostname, or None if it has none.'''
    if url is None:
        return None
    return urlparse(url).hostname


def find_db_file(filename):
    if not (filename is None or filename in ["", "-"]):
        return filename

    for maybe in "od.db /srv/bv/od.db".split():
        if os.path.exists(maybe):
            return maybe
    raise ValueError("no default db file found")


def open_db(filename):
    filename = find_db_file(filename)
    # print(f'using {filename=}')
    Path(filename).parent.mkdir(parents=True, exist_ok=True)

    def adapt_datetime(ts):
        return time.mktime(ts.timetuple())

    def regexp(y, x, search=re.search):
        return 1 if search(y, x) else 0

    conn = sqlite3.connect(filename,
                           detect_types=sqlite3.PARSE_DECLTYPES |
                           sqlite3.PARSE_COLNAMES)
    conn.create_function('regexp', 2, regexp)
    conn.create_function('host', 1, url_host)

    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS
    urls
    (id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT,
    content_type TEXT,
    content_length INTEGER,
    etag TEXT,
    check_time TIMESTAMP,
    date TIMESTAMP,
    last_modified TIMESTAMP,
    http_code INTEGER
    );''')
    cur.execute('''CREATE INDEX IF NOT EXISTS
    urls_index ON urls(url);''')
    cur.execute('''CREATE INDEX IF NOT EXISTS
    urls_type ON urls(content_type);''')
    conn.commit()
    return conn


def insert_db(cur, dat):
    keys = dat.keys()
    sqlkeys = [k.lower().replace('-', '_') for k in keys]
    vals = [dat[k] for k in keys]
    # sql = 'INSERT INTO  urls(%s) VALUES (%s);' \
    # % (', '.join(sqlkeys), ','.join(['?']*len(keys)))
    url = dat["url"]
    vallist = ', '.join(sqlkeys)
    qqq = ','.join(['?']*len(keys))

    sql = '''INSERT OR REPLACE INTO  urls(ID, %s)
             VALUES ((select ID from urls WHERE url = "%s"), %s);''' \
                 % (vallist, url, qqq)
    cur.execute(sql, vals)


def load_db(db, log):
    cur = db.cursor()
    for dat in log:
        insert_db(cur, dat)


def mark_urls(conn, updates):
    '''Update http_code/check_time for a batch of urls.

    updates is an iterable of (url, http_code, check_time) tuples.
    '''
    cur = conn.cursor()
    cur.executemany(
        'UPDATE urls SET http_code = ?, check_time = ? WHERE url = ?;',
        [(http_code, check_time, url) for url, http_code, check_time in updates])
    conn.commit()
    return cur.rowcount


def vacuum(conn):
    '''Reclaim unused space, e.g. after a bulk delete. Commits first,
    since VACUUM cannot run inside a transaction.'''
    conn.commit()
    conn.execute('VACUUM')


def row_to_dict(cur, row):
    d = dict()
    for idx, col in enumerate(cur.description):
        d[col[0]] = row[idx]
    return d


class Context:
    def __init__(self, dbfile):
        self.dbfile = dbfile

    def connect(self):
        return open_db(self.dbfile)
