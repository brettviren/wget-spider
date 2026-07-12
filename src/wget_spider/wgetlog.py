'''Parsing of wget --server-response spider log output.'''
import time
from datetime import datetime

# list of things that wget reports which are recognied here.
# anything not listed is ignored.
# these are a sub-set of the table colums.
known_wget_headers = [
    'Content-Type',
    'Content-Length',
    'Etag',
    'Date',
    'Last-Modified',
]


def parse_keyval(key, val):
    val = val.strip()

    # remove unknown headers
    if key not in known_wget_headers:
        # print("Skipping header: %s : %s" % (key, val))
        return None

    if key in ('Date', 'Last-Modified'):
        # Sat, 29 Dec 2018 12:37:31 GMT
        try:
            _, dstr = val.split(',', 1)
            dt = time.strptime(dstr.strip(), '%d %b %Y %H:%M:%S GMT')
        except ValueError as e:
            print(e)
            print(val)
            print("returning 'now' instead")
            return datetime.now()
        return datetime(*dt[:6])

    if key == 'Content-Length':
        return int(val)

    if key == 'ETag':
        if val.startswith('"'):
            return val[1:-1]
        return val

    return val


def parse_head(head):
    parts = head.split()
    d = parts[0]
    t = parts[1]
    url = parts[-1]

    dt = map(int, d[2:].split('-') + t[:-2].split(':'))
    dt = datetime(*dt)
    dat = dict(url=url, check_time=dt)
    return dat


def parse(head, block):
    '''
    Parse head line and block lines and return dictionary.

    Raise ValueError if parsing fails
    '''
    dat = parse_head(head)

    for line in block:
        if not line.startswith(" "):
            continue
        line = line.strip()
        if line.startswith("HTTP/"):
            parts = line.split()
            dat['http_code'] = int(parts[1])
            continue
        try:
            key, val = line.split(":", 1)
        except ValueError as e:
            print(e)
            print('Failed to parse: "%s"' % line)
            raise
        val = parse_keyval(key, val)
        if val is None:
            continue
        dat[key] = val

    return dat


def chunker(fp):
    'Generate dictionaries from log stanzas'

    def start(fp):
        'Go to and return next stanza start'
        while True:
            line = fp.readline()
            if not line:
                # print(f'no line in {fp}')
                return None
            line = line[:-1]
            # print(f'start: {line}')
            if line.startswith("--"):
                return line
            continue

    def block(fp):
        'Slurp and return block lines'
        lines = list()
        while True:
            line = fp.readline()
            if not line:
                return lines
            line = line[:-1]
            if not line.strip():
                return lines
            lines.append(line)

    last_url = None
    while True:
        head = start(fp)
        if not head:
            # print('no head')
            return
        body = block(fp)
        if not body:
            # print('no body')
            return
        dat = parse(head, body)

        # wget apparently does some look-before-leap error handling
        # and this can cause duplicate log blurbs.
        if dat['url'] == last_url:
            continue
        last_url = dat['url']

        yield dat


def open_log(filename):
    return chunker(open(filename, "r", encoding='utf-8', errors='ignore'))
