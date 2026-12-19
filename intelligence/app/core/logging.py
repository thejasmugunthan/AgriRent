from __future__ import annotations

import logging
import sys


# Configure root stdout logging with the requested verbosity level.
def configure_logging(debug: bool = False) -> None:
    """Configure structured stdout logging for the intelligence microservice."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )
