'''Shared bits for invoking wget as a subprocess.'''

USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.8; rv:21.0) Gecko/20'

WGET_ERROR_MESSAGES = [
    "No problems occurred.",
    "Generic error code.",
    "Parse  error",
    "File I/O error.",
    "Network failure.",
    "SSL verification failure.",
    "Username/password authentication failure.",
    "Protocol errors.",
    "Server issued an error response."
]


def wget_error_message(returncode):
    try:
        return WGET_ERROR_MESSAGES[returncode]
    except IndexError:
        return f'Unknown wget error code: {returncode}'
