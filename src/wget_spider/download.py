'''Bulk wget-based downloading of stored URLs.'''
import subprocess

from .wgetrun import USER_AGENT


def select_urls(conn, where):
    '''Return the list of urls in the db matching the where clause.'''
    cur = conn.cursor()
    cur.execute(f'SELECT url FROM urls WHERE {where}')
    return [row[0] for row in cur.fetchall()]


def build_download_cmd(wait_time):
    return ['wget',
            '--no-check-certificate',
            '--input-file=-',  # read the url list from stdin
            f'--wait={wait_time}',
            '--random-wait',
            f'--user-agent={USER_AGENT}']


def download_urls(urls, wait_time=1.0):
    '''Download urls with wget, feeding the list via its --input-file=-
    stdin convention rather than writing a temporary file.

    wget's own stdout/stderr (progress, errors) pass through directly
    to the caller's, since this is an interactive, possibly long-running
    download rather than something to parse.

    Returns the finished subprocess.CompletedProcess, or None if urls
    is empty (no subprocess is started).
    '''
    urls = list(urls)
    if not urls:
        return None

    cmd = build_download_cmd(wait_time)
    stdin_data = ('\n'.join(urls) + '\n').encode()
    return subprocess.run(cmd, input=stdin_data, shell=False)
