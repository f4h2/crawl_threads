import logging
import logging.config
from pythonjsonlogger import jsonlogger  # pip install python-json-logger
import os

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

def setup_logging():
    formatter = {
        "format": "%(asctime)s %(levelname)s %(name)s %(message)s"
    }

    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,

        "formatters": {
            "json": {
                "()": jsonlogger.JsonFormatter,
                **formatter
            },
            "standard": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            }
        },

        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "standard",
                "level": LOG_LEVEL,
            }
        },

        "root": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
        }
    }

    logging.config.dictConfig(logging_config)
