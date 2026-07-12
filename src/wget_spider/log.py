'''Python logging configuration for the wget_spider package logger.'''
import logging

LOGGER_NAME = 'wget_spider'

LOG_LEVELS = {
    'debug': logging.DEBUG,
    'info': logging.INFO,
    'warning': logging.WARNING,
    'warn': logging.WARNING,
    'error': logging.ERROR,
    'critical': logging.CRITICAL,
}


def resolve_log_level(name):
    try:
        return LOG_LEVELS[str(name).strip().lower()]
    except KeyError:
        raise ValueError(f'unknown log level: {name!r}')


def resolve_log_sink_path(log_sink):
    '''"stdout" means /dev/stdout; anything else is taken as a file path.'''
    if log_sink == 'stdout':
        return '/dev/stdout'
    return log_sink


def configure_logging(log_sink, log_level):
    '''Point the "wget_spider" logger (and its module sub-loggers, via
    propagation) at log_sink, at log_level. Returns the logger.
    '''
    handler = logging.FileHandler(resolve_log_sink_path(log_sink))
    handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s %(name)s: %(message)s'))

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(resolve_log_level(log_level))
    logger.handlers = [handler]
    logger.propagate = False
    return logger
