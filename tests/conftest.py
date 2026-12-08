"""Shared pytest setup: capture every log level, and clean up logging handlers after each test."""

import logging

import pytest

LOGGER_NAMES = ("product_generator", "openai_wrapper")


@pytest.fixture(autouse=True)
def capture_all_log_levels(caplog):
    for name in LOGGER_NAMES:
        caplog.set_level(logging.DEBUG, logger=name)
    yield
    # main() adds console and file handlers; remove them so tests stay independent.
    for name in LOGGER_NAMES:
        named_logger = logging.getLogger(name)
        for handler in list(named_logger.handlers):
            named_logger.removeHandler(handler)
            handler.close()
