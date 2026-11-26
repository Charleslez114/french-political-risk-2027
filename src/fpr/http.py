"""Shared HTTP session with retries, timeouts and a polite User-Agent."""

from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from fpr.config import USER_AGENT

DEFAULT_TIMEOUT = 30


def make_session(total_retries: int = 4, backoff: float = 1.5) -> requests.Session:
    """Return a session that retries on transient errors (429, 5xx)."""
    retry = Retry(
        total=total_retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST"),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def get(session: requests.Session, url: str, **kwargs) -> requests.Response:
    """GET with a default timeout; raises for HTTP errors."""
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    resp = session.get(url, **kwargs)
    resp.raise_for_status()
    return resp
