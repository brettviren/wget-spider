'''One-off wget-based existence checks of individual URLs (as opposed to
recursive spidering).'''
import subprocess
import tempfile
from pathlib import Path

from .wgetlog import open_log
from .wgetrun import USER_AGENT


def check_urls(urls, wait_time=1.0):
    '''Check whether each of urls is still accessible.

    Returns a dict mapping each requested url to the http_code wget
    reported for it (or None if no response was parsed for it, e.g. a
    connection failure).
    '''
    urls = list(urls)
    if not urls:
        return {}

    with tempfile.NamedTemporaryFile(prefix='wget-spider-fsck-',
                                      suffix='.log', delete=False) as tf:
        logfile = Path(tf.name)

    try:
        cmd = ['wget',
               '--no-check-certificate',
               '--spider',  # check for existence, don't download
               '--server-response',  # print headers
               '--retry-on-http-error=429',
               '--tries=3',
               f'--wait={wait_time}',
               '--random-wait',
               '--waitretry=30',
               f'--user-agent={USER_AGENT}',
               f'--output-file={logfile}',
               *urls]
        subprocess.run(cmd, shell=False, capture_output=True)

        results = {}
        for dat in open_log(logfile):
            if dat['url'] in urls:
                results[dat['url']] = dat.get('http_code')
        return {url: results.get(url) for url in urls}
    finally:
        logfile.unlink(missing_ok=True)
