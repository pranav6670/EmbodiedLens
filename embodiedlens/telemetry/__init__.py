"""Telemetry (blueprint §10): every component emits timestamped operation
records with latency, queue wait, status, and a trace_id."""

from embodiedlens.telemetry.emitter import TelemetryEmitter, new_trace

__all__ = ["TelemetryEmitter", "new_trace"]
