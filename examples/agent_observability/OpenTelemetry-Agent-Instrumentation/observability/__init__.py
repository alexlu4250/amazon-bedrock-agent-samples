# A365 Observability — best-effort instrumentation (verify against official sample)
from .a365_setup import (
    setup_a365_observability,
    shutdown_a365_observability,
    invoke_agent_scope,
    inference_scope,
    execute_tool_scope,
)
from .token_cache import cache_agentic_token, get_cached_agentic_token
from .payload_dumper import install_a365_payload_dumper
from .file_span_exporter import install_otel_file_exporter

__all__ = [
    "setup_a365_observability",
    "shutdown_a365_observability",
    "invoke_agent_scope",
    "inference_scope",
    "execute_tool_scope",
    "cache_agentic_token",
    "get_cached_agentic_token",
    "install_a365_payload_dumper",
    "install_otel_file_exporter",
]
