"""
File and URL helpers used across the package.

These helpers never prompt the user and never print: failures are raised as
exceptions so callers (scripts, notebooks, web services) decide how to react.
"""

from __future__ import annotations

import logging
import os
import urllib.request
from pathlib import Path
from urllib.parse import ParseResult, urljoin, urlparse

__all__ = [
    "PathLike",
    "is_web_url",
    "get_file",
    "base_dir_of",
    "validate_file_path",
    "write_text",
]

logger = logging.getLogger(__name__)

PathLike = str | os.PathLike[str]


def is_web_url(file_path: PathLike) -> ParseResult | None:
    """Return the parsed URL if ``file_path`` is an HTTP(S) URL, else ``None``."""
    if not isinstance(file_path, str):
        return None
    try:
        result = urlparse(file_path.strip())
    except ValueError:
        return None
    if result.scheme in ("http", "https") and result.netloc:
        return result
    return None


def get_file(file_path: PathLike, timeout_seconds: float = 15) -> str:
    """Read the text of a local file or an HTTP(S) URL.

    Raises
    ------
    FileNotFoundError, PermissionError, OSError
        If a local file cannot be read.
    urllib.error.URLError
        If a remote file cannot be downloaded.
    """
    if url := is_web_url(file_path):
        logger.info("Downloading %s", url.geturl())
        with urllib.request.urlopen(url.geturl(), timeout=timeout_seconds) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            content = response.read()
            try:
                return content.decode(charset)
            except LookupError:  # the server named a charset Python does not know
                logger.warning("Unknown charset %r for %s; reading as UTF-8", charset, url.geturl())
                return content.decode("utf-8")

    path = Path(str(file_path).strip()).expanduser()
    return path.read_text(encoding="utf-8")


def base_dir_of(file_path: PathLike) -> str:
    """Return the directory (or URL prefix) that imports in ``file_path`` are relative to.

    The result ends with a separator so libcellml can join relative import
    URLs onto it.
    """
    if url := is_web_url(file_path):
        return urljoin(url.geturl(), ".")
    parent = Path(str(file_path).strip()).expanduser().resolve().parent
    return str(parent) + os.sep


def validate_file_path(file_path: PathLike, overwrite: bool = False) -> Path:
    """Prepare ``file_path`` for writing and return it as a :class:`Path`.

    Missing parent directories are created.

    Raises
    ------
    FileExistsError
        If the file exists and ``overwrite`` is ``False``.
    IsADirectoryError
        If ``file_path`` points to a directory.
    """
    path = Path(str(file_path).strip()).expanduser()
    if path.is_dir():
        raise IsADirectoryError(f"Output path is a directory: {path}")
    if path.exists() and not overwrite:
        raise FileExistsError(
            f"'{path}' already exists. Pass overwrite=True to replace it."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def write_text(file_path: PathLike, content: str, overwrite: bool = False) -> Path:
    """Write ``content`` to ``file_path`` (UTF-8) and return the path written."""
    path = validate_file_path(file_path, overwrite=overwrite)
    path.write_text(content, encoding="utf-8")
    logger.info("Wrote %s", path)
    return path
