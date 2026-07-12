import io

from wget_spider.wgetlog import chunker, parse, parse_head


LOG = '''\
--2018-12-29 12:37:31--  http://example.com/level1/level2/file1.ext
  HTTP/1.1 200 OK
  Content-Type: text/plain
  Content-Length: 1234
  Date: Sat, 29 Dec 2018 12:37:31 GMT
  Last-Modified: Fri, 28 Dec 2018 08:00:00 GMT

--2018-12-29 12:37:35--  http://example.com/level1/level2/file2.ext
  HTTP/1.1 404 Not Found
  Content-Type: text/html

'''


def test_parse_head():
    dat = parse_head('--2018-12-29 12:37:31--  http://example.com/foo')
    assert dat['url'] == 'http://example.com/foo'
    assert dat['check_time'].year == 2018
    assert dat['check_time'].month == 12
    assert dat['check_time'].day == 29


def test_parse_stanza():
    head, block = LOG.splitlines()[0], LOG.splitlines()[1:6]
    dat = parse(head, block)
    assert dat['url'] == 'http://example.com/level1/level2/file1.ext'
    assert dat['http_code'] == 200
    assert dat['Content-Type'] == 'text/plain'
    assert dat['Content-Length'] == 1234


def test_chunker_multiple_stanzas():
    stanzas = list(chunker(io.StringIO(LOG)))
    assert len(stanzas) == 2
    assert stanzas[0]['url'] == 'http://example.com/level1/level2/file1.ext'
    assert stanzas[0]['http_code'] == 200
    assert stanzas[1]['url'] == 'http://example.com/level1/level2/file2.ext'
    assert stanzas[1]['http_code'] == 404


def test_chunker_dedups_consecutive_same_url():
    log = '''\
--2018-12-29 12:37:31--  http://example.com/foo
  HTTP/1.1 200 OK

--2018-12-29 12:37:32--  http://example.com/foo
  HTTP/1.1 200 OK

'''
    stanzas = list(chunker(io.StringIO(log)))
    assert len(stanzas) == 1
