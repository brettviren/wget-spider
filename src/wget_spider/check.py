'''One-off wget-based existence checks of individual URLs (as opposed to
recursive spidering).'''
import subprocess
import tempfile
from pathlib import Path

from .wgetlog import open_log
from .wgetrun import USER_AGENT

DEFAULT_TIMEOUT = 5.0
DEFAULT_TRIES = 1


def build_check_cmd(urls, wait_time, timeout, tries, logfile):
    return ['wget',
            '--no-check-certificate',
            '--spider',  # check for existence, don't download
            '--server-response',  # print headers
            '--retry-on-http-error=429',
            f'--tries={tries}',
            f'--wait={wait_time}',
            '--random-wait',
            '--waitretry=30',
            f'--timeout={timeout}',  # bounds dns/connect/read, each attempt
            f'--user-agent={USER_AGENT}',
            f'--output-file={logfile}',
            *urls]


def check_urls(urls, wait_time=1.0, timeout=DEFAULT_TIMEOUT, tries=DEFAULT_TRIES):
    '''Check whether each of urls is still accessible.

    timeout bounds each individual DNS/connect/read phase (wget's
    --timeout) so a non-responsive host doesn't hang indefinitely.
    tries is the number of attempts per url (wget's --tries); since
    timeout already bounds a hang, this defaults to 1 (no retries) to
    avoid multiplying that bound.

    Returns a dict mapping each requested url to the http_code wget
    reported for it (or None if no response was parsed for it, e.g. a
    connection failure or timeout).
    '''
    urls = list(urls)
    if not urls:
        return {}

    with tempfile.NamedTemporaryFile(prefix='wget-spider-fsck-',
                                      suffix='.log', delete=False) as tf:
        logfile = Path(tf.name)

    try:
        cmd = build_check_cmd(urls, wait_time, timeout, tries, logfile)
        subprocess.run(cmd, shell=False, capture_output=True)

        results = {}
        for dat in open_log(logfile):
            if dat['url'] in urls:
                results[dat['url']] = dat.get('http_code')
        return {url: results.get(url) for url in urls}
    finally:
        logfile.unlink(missing_ok=True)
