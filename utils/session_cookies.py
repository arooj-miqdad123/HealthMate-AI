"""Browser cookie session helper using extra-streamlit-components.

Gracefully degrades to in-memory ``st.session_state`` in bare/AppTest runs
where browser components are not mounted.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import streamlit as st

try:
    import extra_streamlit_components as stx
except ImportError:  # pragma: no cover - optional fallback
    stx = None  # type: ignore[assignment]

SESSION_COOKIE_NAME = "hm_session_token"


def get_cookie_manager() -> Any | None:
    """Return a CookieManager instance when running inside a Streamlit browser session."""
    if stx is None:
        return None
    try:
        return stx.CookieManager(key="hm_cookie_mgr")
    except Exception:
        return None


def read_session_cookie(cookie_manager: Any | None) -> str | None:
    """Read the persisted session token cookie if available."""
    if cookie_manager is None:
        return None
    try:
        value = cookie_manager.get(cookie=SESSION_COOKIE_NAME)
        if isinstance(value, str) and value.strip():
            return value.strip()
    except Exception:
        return None
    return None


def write_session_cookie(
    cookie_manager: Any | None,
    raw_token: str,
    ttl_hours: int = 24,
) -> None:
    """Persist the session token in a browser cookie matching DB session expiry."""
    if cookie_manager is None or not raw_token:
        return
    try:
        expires = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)
        cookie_manager.set(
            SESSION_COOKIE_NAME,
            raw_token,
            expires_at=expires,
            same_site="lax",
            key="hm_cookie_set",
        )
    except Exception:
        pass


def clear_session_cookie(cookie_manager: Any | None) -> None:
    """Delete the session token cookie on logout."""
    if cookie_manager is None:
        return
    try:
        cookie_manager.delete(SESSION_COOKIE_NAME, key="hm_cookie_del")
    except Exception:
        pass
