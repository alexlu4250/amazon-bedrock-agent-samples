"""
Capture every HTTP POST the A365 OTel exporter makes to the /traces endpoint,
plus the correlation IDs and status info in the response, and append each
record as one JSON object per line in a JSONL file.

Install BEFORE setup_a365_observability() so the monkey-patch is in place
when the exporter instance is constructed.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict

logger = logging.getLogger(__name__)

_DEFAULT_PATH = "a365_export.jsonl"
_installed = False


def _utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _redact_headers(headers: Any) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        items = headers.items() if hasattr(headers, "items") else dict(headers).items()
    except Exception:
        return {"__unparsable__": repr(headers)}
    for k, v in items:
        key = str(k)
        if key.lower() == "authorization":
            sv = str(v)
            # keep just the scheme + last 8 chars for sanity, redact the rest
            tail = sv[-8:] if len(sv) > 8 else "***"
            out[key] = f"Bearer <redacted, tail={tail}>"
        else:
            out[key] = str(v)
    return out


def _safe_json_loads(body: Any) -> Any:
    if body is None:
        return None
    try:
        if isinstance(body, (bytes, bytearray)):
            body = body.decode("utf-8", errors="replace")
        if isinstance(body, str):
            return json.loads(body)
    except Exception:
        pass
    return None


def _append_record(path: str, record: Dict[str, Any]) -> None:
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str))
            f.write("\n")
    except Exception as e:  # never let dumping break the exporter
        logger.debug("a365 payload dump failed: %s", e)


def install_a365_payload_dumper(path: str | None = None) -> bool:
    """
    Monkey-patch the A365 exporter so that each POST to the /traces endpoint
    is recorded to `path` (default: a365_export.jsonl in CWD).

    Returns True if the patch was installed, False if the SDK module wasn't
    importable (A365 not installed) or it was already installed.
    """
    global _installed
    if _installed:
        return False

    target_path = path or os.environ.get("A365_EXPORT_DUMP_PATH", _DEFAULT_PATH)

    try:
        from microsoft.opentelemetry.a365.core.exporters import (
            agent365_exporter as _mod,
        )
    except Exception as e:
        logger.debug("A365 exporter not importable; payload dumper not installed: %s", e)
        return False

    original_init = _mod._Agent365Exporter.__init__

    def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        original_init(self, *args, **kwargs)
        try:
            original_post = self._session.post

            def wrapped_post(url, *a, **kw):  # type: ignore[no-untyped-def]
                # body may be passed positionally as the 2nd arg or as data=
                body = kw.get("data")
                if body is None and a:
                    body = a[0]
                headers = kw.get("headers") or {}
                request_record: Dict[str, Any] = {
                    "timestamp": _utc_now_iso(),
                    "direction": "request",
                    "url": url,
                    "headers": _redact_headers(headers),
                    "body_bytes": (
                        len(body) if hasattr(body, "__len__") else None
                    ),
                    "payload": _safe_json_loads(body),
                }
                _append_record(target_path, request_record)

                try:
                    resp = original_post(url, *a, **kw)
                except Exception as e:
                    _append_record(target_path, {
                        "timestamp": _utc_now_iso(),
                        "direction": "response_error",
                        "url": url,
                        "error": repr(e),
                    })
                    raise

                try:
                    resp_text = resp.text or ""
                except Exception:
                    resp_text = ""
                correlation_id = None
                try:
                    correlation_id = (
                        resp.headers.get("x-ms-correlation-id")
                        or resp.headers.get("request-id")
                    )
                except Exception:
                    pass

                _append_record(target_path, {
                    "timestamp": _utc_now_iso(),
                    "direction": "response",
                    "url": url,
                    "status_code": getattr(resp, "status_code", None),
                    "correlation_id": correlation_id,
                    "response_headers": (
                        dict(resp.headers) if hasattr(resp, "headers") else {}
                    ),
                    "response_body_truncated": resp_text[:2000],
                })
                return resp

            self._session.post = wrapped_post
        except Exception as e:
            logger.debug("Failed to wrap A365 exporter session.post: %s", e)

    _mod._Agent365Exporter.__init__ = patched_init  # type: ignore[assignment]
    _installed = True
    logger.info("A365 payload dumper installed; writing to %s", target_path)
    return True
