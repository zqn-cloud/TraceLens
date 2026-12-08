"""Minimal stand-in for the standard-library ``pipes`` module, removed in Python 3.13.

The pinned youtube-dl snapshot imports ``pipes`` for ``pipes.quote`` only. On Python 3.12
and earlier the standard library's own module is found first and this file is unused.
"""
from shlex import quote  # noqa: F401
