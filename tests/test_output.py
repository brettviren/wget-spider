import io

from wget_spider.output import render, render_csv, render_dict, render_json, render_table


COLUMNS = ['host', 'n']
ROWS = [('example.com', 3), ('example.org', 1)]


def test_render_table():
    out = io.StringIO()
    render_table(COLUMNS, ROWS, out=out)
    lines = out.getvalue().splitlines()
    assert lines[0] == 'host        | n'
    assert lines[1] == '------------+--'
    assert lines[2] == 'example.com | 3'
    assert lines[3] == 'example.org | 1'


def test_render_csv():
    out = io.StringIO()
    render_csv(COLUMNS, ROWS, out=out)
    assert out.getvalue() == 'host,n\r\nexample.com,3\r\nexample.org,1\r\n'


def test_render_json():
    out = io.StringIO()
    render_json(COLUMNS, ROWS, out=out)
    lines = out.getvalue().splitlines()
    assert lines[0] == '{"host": "example.com", "n": 3}'
    assert lines[1] == '{"host": "example.org", "n": 1}'


def test_render_dict():
    out = io.StringIO()
    render_dict(COLUMNS, ROWS, out=out)
    lines = out.getvalue().splitlines()
    assert lines[0] == "{'host': 'example.com', 'n': 3}"


def test_render_dispatches_by_format():
    out = io.StringIO()
    render('csv', COLUMNS, ROWS, out=out)
    assert out.getvalue().startswith('host,n')
