'''Recursive wget-based spidering of a site.'''
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from .config import default_cache_dir
from .wgetrun import USER_AGENT


@dataclass
class SpiderResult:
    logfile: Path
    size_bytes: int
    returncode: int
    stdout: bytes


def spider_site(site, wait_time, cache_root=None):
    '''Run wget --spider recursively over site, logging to a per-run file.

    Returns a SpiderResult. Raises ValueError if site has no hostname.
    '''
    p = urlparse(site)
    if not p.hostname:
        raise ValueError(f'does not look like a site: {site}')

    if cache_root is None:
        cache_root = default_cache_dir()

    now = datetime.now()
    ts = now.strftime("%Y%m%d-%H%M%S")

    cdir = Path(cache_root) / p.hostname

    cookies = cdir / "cookies"
    logsdir = cdir / "logs"
    logsdir.mkdir(parents=True, exist_ok=True)

    logfile = logsdir / ts

    cmd = ['wget',
           '--no-check-certificate',
           '--no-parent',  # don't walk out of the starting URL
           '--execute', 'robots=off',
           '--reject', r'\?C=,*.m4b,random,*.lit',
           f'--load-cookies={cookies}',
           f'--save-cookies={cookies}',
           '--keep-session-cookies',
           '--recursive',  # the actual spidering
           '--level=inf',  # continue down subdirectories as far as possible
           '--spider',  # check for existence, not download "pages".
           '--server-response',  # print headers
           '--no-directories',  # don't save directory hiearchy
           '--retry-on-http-error=429',
           '--tries=3',
           f'--wait={wait_time}',
           '--random-wait',
           '--waitretry=30',
           f'--user-agent={USER_AGENT}',
           f'--output-file={logfile}',
           site]
    proc = subprocess.run(cmd, shell=False, cwd=cdir, capture_output=True)

    siz = 0
    if logfile.exists():
        with logfile.open() as fp:
            for line in fp.readlines():
                if line.startswith("Length: "):
                    chunks = line.split(" ")
                    try:
                        this_size = int(chunks[1])
                    except ValueError:
                        continue
                    siz += this_size

    return SpiderResult(logfile=logfile, size_bytes=siz,
                         returncode=proc.returncode, stdout=proc.stdout)
