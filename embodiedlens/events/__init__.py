"""Event system: the typed schema (blueprint §6) and the bus that joins the
real-time and cognitive planes."""

from embodiedlens.events.schema import EVENT_TYPES, Event

__all__ = ["Event", "EVENT_TYPES"]
