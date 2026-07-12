'''Re-check stored URLs for continued accessibility.'''
import logging
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

from .db import mark_urls

logger = logging.getLogger(__name__)


def url_to_base(url, level):
    '''Truncate url's path to at most level leading directory segments.

    level must be >= 0. The final path segment (the filename) is never
    counted as a directory. If url has fewer directory segments than
    level, all of them are used.
    '''
    if level < 0:
        raise ValueError("url_to_base is only defined for level >= 0")

    p = urlparse(url)
    segments = [s for s in p.path.split('/') if s]
    dirs = segments if p.path.endswith('/') else segments[:-1]
    dirs = dirs[:level]

    prefix = f'{p.scheme}://{p.netloc}/'
    if not dirs:
        return prefix
    return prefix + '/'.join(dirs) + '/'


def group_by_level(urls, level):
    '''Map base url (per url_to_base) to the list of urls that fall under it.'''
    bins = {}
    for url in urls:
        base = url_to_base(url, level)
        bins.setdefault(base, []).append(url)
    return bins


def classify(http_code):
    '''Classify an http_code as "ok" (2xx/3xx) or "fail" (anything else, incl. None).'''
    if http_code is None:
        return "fail"
    return "ok" if 200 <= http_code < 400 else "fail"


def is_unanimous(codes):
    '''True if every code in codes classifies the same way.'''
    return len({classify(c) for c in codes}) <= 1


def representative_code(codes):
    '''Most common code in codes; ties broken by first occurrence.'''
    counts = {}
    order = []
    for c in codes:
        if c not in counts:
            counts[c] = 0
            order.append(c)
        counts[c] += 1
    best = order[0]
    for c in order[1:]:
        if counts[c] > counts[best]:
            best = c
    return best


@dataclass
class MarkAction:
    '''A (would-be) http_code/check_time update to a set of urls.

    base is the bin's base url in grouped mode, or None in exhaustive
    mode (where urls sharing the same resulting http_code are grouped
    together purely for reporting purposes).
    '''
    base: str | None
    urls: list
    http_code: int | None


@dataclass
class FsckReport:
    checked: int = 0
    marked: int = 0
    warnings: list = field(default_factory=list)
    actions: list = field(default_factory=list)

    def code_counts(self):
        '''Number of (marked or would-be-marked) urls per http_code.'''
        counts = defaultdict(int)
        for action in self.actions:
            counts[action.http_code] += len(action.urls)
        return dict(counts)


def run_fsck(conn, where, level, samples, checker, now=datetime.now, dry_run=False):
    '''Check candidate urls (matching where) for accessibility and update
    their http_code/check_time in the db, unless dry_run is True, in
    which case the checks are still performed but the db is left
    untouched; report.actions describes what would have been marked.

    checker: Callable[[list[str]], dict[str, int | None]] performs the
    actual accessibility checks (production default: check.check_urls).

    See module docstring / CLAUDE fsck spec for level/samples semantics.
    '''
    cur = conn.cursor()
    logger.debug('collecting candidate urls from db (where=%r)', where)
    cur.execute(f'SELECT url FROM urls WHERE {where}')
    candidates = [row[0] for row in cur.fetchall()]
    logger.debug('collected %d candidate urls', len(candidates))

    report = FsckReport()
    if not candidates:
        return report

    logger.debug('beginning checks: level=%d samples=%s dry_run=%s',
                  level, samples, dry_run)

    if level < 0:
        if samples is not None:
            report.warnings.append(
                '--samples ignored because --level is negative (exhaustive check)')
        logger.debug('checking %d urls (exhaustive)', len(candidates))
        results = checker(candidates)
        report.checked += len(candidates)
        ts = now()

        by_code = defaultdict(list)
        for url in candidates:
            by_code[results.get(url)].append(url)
        for code, urls in by_code.items():
            report.actions.append(MarkAction(base=None, urls=urls, http_code=code))

        if not dry_run:
            mark_urls(conn, [(url, results.get(url), ts) for url in candidates])
        report.marked += len(candidates)
        return report

    bins = group_by_level(candidates, level)
    for base, bin_urls in bins.items():
        if samples is None:
            logger.debug('checking base url %s (%d urls in bin)', base, len(bin_urls))
            results = checker([base])
            report.checked += 1
            code = results.get(base)
            ts = now()
            report.actions.append(MarkAction(base=base, urls=list(bin_urls), http_code=code))
            if not dry_run:
                mark_urls(conn, [(url, code, ts) for url in bin_urls])
            report.marked += len(bin_urls)
            continue

        n = min(samples, len(bin_urls))
        sample_urls = random.sample(bin_urls, n)
        logger.debug('checking %d sampled urls under %s', len(sample_urls), base)
        results = checker(sample_urls)
        report.checked += len(sample_urls)
        codes = [results.get(u) for u in sample_urls]

        if is_unanimous(codes):
            code = representative_code(codes)
            ts = now()
            report.actions.append(MarkAction(base=base, urls=list(bin_urls), http_code=code))
            if not dry_run:
                mark_urls(conn, [(url, code, ts) for url in bin_urls])
            report.marked += len(bin_urls)
        else:
            sampled = dict(zip(sample_urls, codes))
            report.warnings.append(f'{base}: not unanimous {sampled}')

    return report
