#!/usr/bin/env -S uv run --script
# -*- python -*-
# /// script
# dependencies = ["click"]
# ///
import json
import sys
from urllib.parse import unquote

import click

from .check import DEFAULT_TIMEOUT, DEFAULT_TRIES, check_urls
from .config import load_settings, resolve_db_path, resolve_setting
from .db import Context, load_db, row_to_dict, vacuum
from .download import download_urls, select_urls
from .fsck import run_fsck
from .log import configure_logging
from .output import render
from .spider import spider_site
from .wgetlog import open_log
from .wgetrun import wget_error_message


CONTEXT_SETTINGS = dict(help_option_names=['-h', '--help'])

TOP_LEVEL_SETTINGS = ('db', 'log_sink', 'log_level')


@click.group(context_settings=CONTEXT_SETTINGS)
@click.option("--db", default=None,
              help="Path to the sqlite database (default: XDG state dir)")
@click.option("-c", "--config", "config_path", default=None,
              type=click.Path(dir_okay=False),
              help="Path to config.toml (default: XDG config dir)")
@click.option("-l", "--log-sink", default=None,
              help="Where to send log output: 'stdout' (default) or a file path")
@click.option("-L", "--log-level", default=None,
              help="Python logging level (default: info)")
@click.pass_context
def cli(ctx, db, config_path, log_sink, log_level):
    '''
    Spider a web site, make a DB of URLs found, query DB.

    Configuration is layered, last-one-wins: environment variables,
    then config.toml, then these command line options.
    '''
    settings = load_settings(config_path)
    ctx.default_map = {k: v for k, v in settings.items() if k not in TOP_LEVEL_SETTINGS}
    ctx.obj = Context(resolve_db_path(db, settings))

    configure_logging(resolve_setting(log_sink, settings, 'log_sink', 'stdout'),
                       resolve_setting(log_level, settings, 'log_level', 'info'))


@cli.command("clean")
@click.pass_context
def cli_clean(ctx):
    '''Clean some unwanted entries from the DB file.'''
    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM urls WHERE url LIKE "%/?%";')
        print(f'deleted {cur.rowcount} parameter urls')


@cli.command("purge", no_args_is_help=True)
@click.argument("where")
@click.pass_context
def cli_purge(ctx, where):
    '''
    Purge some unwanted entries from the DB file, then VACUUM to reclaim space.
    '''
    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM urls WHERE %s' % where)
        print(f'purged {cur.rowcount} parameter urls')
        vacuum(conn)


@cli.command("load", no_args_is_help=True)
@click.argument("logfile")
@click.pass_context
def cli_load(ctx, logfile):
    '''load a wget log file into the db'''
    log = open_log(logfile)
    with ctx.obj.connect() as conn:
        load_db(conn, log)


@cli.command("parse", no_args_is_help=True)
@click.argument("logfile")
@click.pass_context
def cli_parse(ctx, logfile):
    '''load a wget log file to check parsing'''
    log = open_log(logfile)
    for dat in log:
        print(dat)


def dump_dict(dat, *args):
    print(dat)


def dump_json(dat, *args):
    print(json.dumps(dat))


def dump_format(dat, pat):
    dat['url'] = unquote(dat['url'])
    print(pat.format(**dat))


@cli.command("count", no_args_is_help=True)
@click.argument("where")
@click.pass_context
def cli_count(ctx, where):
    '''count <where> [<dbfile> [pattern]]'''
    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        cur.execute('SELECT COUNT (*) FROM urls WHERE %s' % where)
        print(cur.fetchone()[0])


@cli.command("find", no_args_is_help=True)
@click.option('-p', '--pattern', default='{url}')
@click.argument("where", nargs=-1)
@click.pass_context
def cli_find(ctx, where, pattern):
    '''search DB and format results

    Example WHERE's:

    - column_1 = 100;

    - column_2 IN (1,2,3);

    - column_3 LIKE 'An%';

    - column_4 BETWEEN 10 AND 20;

    - "url like '%/series/%bodyguard%720p%' and content_type <> 'text/html'"

    - "url regexp '.*/series/[^/]+/$'"
    '''
    where = ' '.join(where)
    if not where:
        where = "true"

    if not pattern or pattern in ["raw", "dict"]:
        out = dump_dict
    elif pattern == "json":
        out = dump_json
    else:
        out = dump_format

    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM urls WHERE %s' % where)
        for one in cur.fetchall():
            d = row_to_dict(cur, one)
            out(d, pattern)


@cli.command("grep", no_args_is_help=True)
@click.argument("regexp", nargs=-1)
@click.pass_context
def cli_grep(ctx, regexp):
    '''grep URLs'''
    regexp = ' '.join(regexp)

    out = dump_format

    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        query = f"SELECT * FROM urls WHERE lower(url) REGEXP '{regexp}' "
        sys.stderr.write(f'{query=}\n')
        cur.execute(query)
        for one in cur.fetchall():
            d = row_to_dict(cur, one)
            out(d, "'{url}'")


@cli.command("query", no_args_is_help=True)
@click.option('-f', '--format', 'output_format',
              type=click.Choice(['table', 'csv', 'json', 'dict']),
              default='table', help="Output format")
@click.argument("sql", nargs=-1)
@click.pass_context
def cli_query(ctx, sql, output_format):
    '''Run a SQL statement against the database and print results.

    SQL is joined from the remaining arguments, so it usually doesn't
    need to be quoted as a single shell argument (but should be if it
    contains characters your shell would otherwise interpret, like
    ';' or '*'). A helper SQL function, host(url), is available for
    extracting a url's hostname.

    Examples:

    \b
      # urls that came back not-ok on their last check
      wget-spider query "select url, http_code from urls where http_code >= 400"

    \b
      # count of urls per content type, as csv
      wget-spider query -f csv "select content_type, count(*) as n
        from urls group by content_type order by n desc"

    \b
      # every host that has contributed entries to the db
      wget-spider query "select distinct host(url) as host from urls order by host"
    '''
    sql = ' '.join(sql)
    with ctx.obj.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        if cur.description is None:
            conn.commit()
            print(f'{cur.rowcount} rows affected')
            return
        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()

    render(output_format, columns, rows)


@cli.command("spider", no_args_is_help=True)
@click.argument("site")
@click.option('-w', '--wait-time', default=1, help="Wait time in seconds")
@click.pass_context
def cli_spider(ctx, site, wait_time):
    '''Spider a site'''
    try:
        result = spider_site(site, wait_time)
    except ValueError as e:
        raise click.BadArgumentUsage(str(e))

    print(f'logging to: {result.logfile}')
    if result.returncode:
        print(f'wget returns error: {wget_error_message(result.returncode)}')
    if result.stdout:
        print(result.stdout.decode())
    print(f'{result.size_bytes / 1e9:.3f} GB')

    log = open_log(result.logfile)
    with ctx.obj.connect() as conn:
        load_db(conn, log)


@cli.command("download", no_args_is_help=True)
@click.option('-w', '--wait-time', default=1.0, type=float,
              help="Wait time in seconds between downloads")
@click.option('-n', '--dry-run', is_flag=True,
              help="Print the urls that would be downloaded, without downloading")
@click.argument("where", nargs=-1)
@click.pass_context
def cli_download(ctx, where, wait_time, dry_run):
    '''Download stored URLs with wget.

    WHERE selects which urls to download (same syntax as the
    "find"/"count" commands' WHERE argument; defaults to all urls).
    Urls are fed to wget via its --input-file=- (stdin) convention.
    '''
    where = ' '.join(where) or "true"

    with ctx.obj.connect() as conn:
        urls = select_urls(conn, where)

    if dry_run:
        for url in urls:
            print(url)
        return

    if not urls:
        print('no urls matched')
        return

    download_urls(urls, wait_time)


@cli.command("fsck", no_args_is_help=True)
@click.option('-l', '--level', default=1, type=int,
              help="Path directory depth to group candidates for sampling; "
                   "negative means exhaustive check, no grouping")
@click.option('-s', '--samples', default=None, type=int,
              help="Number of file URLs to sample per group "
                   "(default: check only the group's base URL)")
@click.option('-w', '--wait-time', default=1.0, type=float,
              help="Wait time in seconds between checks")
@click.option('-t', '--timeout', default=DEFAULT_TIMEOUT, type=float,
              help="Per-request connect/read timeout in seconds, "
                   "so a non-responsive host doesn't hang indefinitely")
@click.option('-r', '--tries', default=DEFAULT_TRIES, type=int,
              help="Number of attempts per url before giving up")
@click.option('-n', '--dry-run', is_flag=True,
              help="Show what would be checked/marked without updating the database")
@click.argument("where", nargs=-1)
@click.pass_context
def cli_fsck(ctx, where, level, samples, wait_time, timeout, tries, dry_run):
    '''Check that stored URLs are still accessible.

    WHERE selects the candidate URLs to check (same syntax as the
    "find"/"count" commands' WHERE argument; defaults to all URLs).
    Updates each accessible-or-not URL's http_code and check_time.
    '''
    where = ' '.join(where) or "true"

    with ctx.obj.connect() as conn:
        report = run_fsck(conn, where, level, samples,
                           checker=lambda urls: check_urls(urls, wait_time, timeout, tries),
                           dry_run=dry_run)

    verb = 'would mark' if dry_run else 'marked'
    print(f'checked {report.checked}, {verb} {report.marked} urls')
    for code, count in sorted(report.code_counts().items(), key=lambda kv: (kv[0] is None, kv[0])):
        print(f'  http_code {code}: {count} urls')
    if dry_run:
        for action in report.actions:
            label = action.base or 'exhaustive'
            print(f'  {label}: http_code={action.http_code} -> {len(action.urls)} urls')
    for warning in report.warnings:
        print(f'warning: {warning}')


if __name__ == '__main__':
    cli()
