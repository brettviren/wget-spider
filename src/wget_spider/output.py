'''Rendering query result rows in different output formats.'''
import csv
import json
import sys


def rows_to_dicts(columns, rows):
    return [dict(zip(columns, row)) for row in rows]


def render_table(columns, rows, out=sys.stdout):
    str_rows = [[str(v) for v in row] for row in rows]
    widths = [len(c) for c in columns]
    for row in str_rows:
        for i, v in enumerate(row):
            widths[i] = max(widths[i], len(v))

    def fmt_row(values):
        return ' | '.join(v.ljust(w) for v, w in zip(values, widths))

    print(fmt_row(columns), file=out)
    print('-+-'.join('-' * w for w in widths), file=out)
    for row in str_rows:
        print(fmt_row(row), file=out)


def render_csv(columns, rows, out=sys.stdout):
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows(rows)


def render_json(columns, rows, out=sys.stdout):
    for d in rows_to_dicts(columns, rows):
        print(json.dumps(d, default=str), file=out)


def render_dict(columns, rows, out=sys.stdout):
    for d in rows_to_dicts(columns, rows):
        print(d, file=out)


RENDERERS = {
    'table': render_table,
    'csv': render_csv,
    'json': render_json,
    'dict': render_dict,
}


def render(fmt, columns, rows, out=sys.stdout):
    RENDERERS[fmt](columns, rows, out)
