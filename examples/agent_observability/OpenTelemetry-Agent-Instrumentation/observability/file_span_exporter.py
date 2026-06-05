"""
Vendor-neutral OpenTelemetry span dumper.

Writes each finished span as one JSON line using ReadableSpan.to_json().
This is the same shape OpenTelemetry's built-in ConsoleSpanExporter emits and
mirrors what any OTLP-compatible backend (Jaeger, Tempo, Honeycomb,
Arize Phoenix, Langfuse, Datadog, Dynatrace, New Relic, ...) would ingest
when the SDK exports via OTLP.

The file contains NO A365-specific endpoint/auth wrapping — only the OTel
span representation that the active instrumentation chose to emit.
"""
from __future__ import annotations

import json
import logging
import os
import threading
from typing import Optional, Sequence

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

logger = logging.getLogger(__name__)

_DEFAULT_PATH = "otel_spans.jsonl"
_installed_path: Optional[str] = None
_pending_path: Optional[str] = None
_lock = threading.Lock()


class JsonFileSpanExporter(SpanExporter):
    """Append each span as one JSON line to a file."""

    def __init__(self, path: str):
        self._path = path
        self._file_lock = threading.Lock()
        try:
            open(self._path, "w", encoding="utf-8").close()
        except Exception as e:
            logger.warning("Could not truncate %s: %s", self._path, e)

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            with self._file_lock:
                with open(self._path, "a", encoding="utf-8") as f:
                    for span in spans:
                        try:
                            line = span.to_json(indent=None)
                        except Exception:
                            line = json.dumps({
                                "name": getattr(span, "name", "unknown"),
                                "error": "to_json failed",
                            })
                        f.write(line)
                        f.write("\n")
            return SpanExportResult.SUCCESS
        except Exception as e:
            logger.error("JsonFileSpanExporter export failed: %s", e)
            return SpanExportResult.FAILURE

    def shutdown(self) -> None:
        return

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


def install_otel_file_exporter(path: Optional[str] = None) -> bool:
    """Attach a JsonFileSpanExporter to the active global tracer provider.

    Idempotent. If no SDK tracer provider is registered yet (the global is
    still a ProxyTracerProvider), the path is remembered and the next call
    after a provider is installed will succeed. Callers may invoke this both
    before and after provider setup.
    """
    global _installed_path, _pending_path
    target = path or _pending_path or os.environ.get(
        "OTEL_SPANS_DUMP_PATH", _DEFAULT_PATH
    )
    with _lock:
        if _installed_path is not None:
            return False
        provider = trace.get_tracer_provider()
        if not hasattr(provider, "add_span_processor"):
            _pending_path = target
            logger.debug(
                "No SDK tracer provider yet (%s); deferring OTel file exporter -> %s",
                type(provider).__name__,
                target,
            )
            return False
        try:
            provider.add_span_processor(
                SimpleSpanProcessor(JsonFileSpanExporter(target))
            )
            _installed_path = target
            _pending_path = None
            logger.info(
                "OTel file span exporter installed; writing to %s", target
            )
            return True
        except Exception as e:
            logger.warning("Failed to install OTel file exporter: %s", e)
            return False
