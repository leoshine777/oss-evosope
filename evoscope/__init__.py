"""OSS-EvoScope -- open-source repository evolution analysis platform.

The package is organised as a small, testable pipeline::

    mining  -> metrics -> analysis -> viz / web

Every stage is a pure function over plain dataclasses, which keeps the
expensive part (reading a Git history) decoupled from the analytics and
from the presentation layer.
"""

from __future__ import annotations

__version__ = "1.0.0"
__all__ = ["__version__"]
