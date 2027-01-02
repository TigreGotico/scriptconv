"""Model downloads into the scriptconv cache, checked by sha256."""
import hashlib
import http.client
import logging
import os
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from scriptconv.phonemizers.base import ModelUnavailableError

LOG = logging.getLogger(__name__)


class ModelDownloadError(ModelUnavailableError):
    """A model download failed or gave bytes with another sha256."""


def cache_dir() -> Path:
    """``<base>/scriptconv``; ``<base>`` is ``$SCRIPTCONV_CACHE``, else ``$XDG_CACHE_HOME``, else ``~/.cache``."""
    base = (os.environ.get("SCRIPTCONV_CACHE") or os.environ.get("XDG_CACHE_HOME")
            or os.path.expanduser("~/.cache"))
    return Path(base) / "scriptconv"


def fetch(url: str, sha256: Optional[str], name: str) -> Path:
    """The path ``cache_dir()/<name>`` of the file at *url*, downloaded when it is missing.

    The download goes to a temporary file in the same directory. It replaces
    the destination only when its sha256 is *sha256*; ``None`` skips the check.

    Raises:
        ModelDownloadError: If the download fails or the sha256 differs.
    """
    dest = cache_dir() / name
    if dest.is_file():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=dest.parent, prefix=".download-", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        LOG.info("downloading %s to %s", url, dest)
        digest = hashlib.sha256()
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(url) as resp:
            while chunk := resp.read(1024 * 1024):
                digest.update(chunk)
                out.write(chunk)
        if sha256 is not None and digest.hexdigest() != sha256:
            raise ModelDownloadError(
                f"the download from {url} has sha256 {digest.hexdigest()}, not {sha256}")
        os.replace(tmp, dest)
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        raise ModelDownloadError(f"cannot download {url} to {dest}: {e!r}") from e
    finally:
        tmp.unlink(missing_ok=True)
    return dest
