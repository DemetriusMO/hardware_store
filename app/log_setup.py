import logging
import os
from logging.handlers import RotatingFileHandler


class RequestContextFilter(logging.Filter):
    def filter(self, record):
        try:
            from flask import has_request_context, request
        except Exception:
            return True

        if has_request_context():
            record.method = request.method
            record.path = request.path
            record.remote_addr = request.headers.get('X-Forwarded-For', request.remote_addr or '-')
        else:
            record.method = '-'
            record.path = '-'
            record.remote_addr = '-'
        return True


def configure_logging(app):
    if getattr(app, '_custom_logging_configured', False):
        return

    log_level = getattr(logging, str(app.config.get('LOG_LEVEL', 'INFO')).upper(), logging.INFO)
    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s %(remote_addr)s %(method)s %(path)s :: %(message)s'
    )
    context_filter = RequestContextFilter()

    app.logger.setLevel(log_level)
    app.logger.propagate = False

    if not app.logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(log_level)
        stream_handler.setFormatter(formatter)
        stream_handler.addFilter(context_filter)
        app.logger.addHandler(stream_handler)
    else:
        for handler in app.logger.handlers:
            handler.setLevel(log_level)
            handler.setFormatter(formatter)
            handler.addFilter(context_filter)

    if app.config.get('ENABLE_FILE_LOGGING', True) and not app.testing:
        os.makedirs(app.config['LOG_DIR'], exist_ok=True)
        log_path = os.path.join(app.config['LOG_DIR'], app.config['LOG_FILE'])
        existing_file_handler = next(
            (handler for handler in app.logger.handlers if isinstance(handler, RotatingFileHandler)),
            None,
        )
        if existing_file_handler is None:
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=app.config['LOG_MAX_BYTES'],
                backupCount=app.config['LOG_BACKUP_COUNT'],
                encoding='utf-8',
            )
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            file_handler.addFilter(context_filter)
            app.logger.addHandler(file_handler)

    app._custom_logging_configured = True
