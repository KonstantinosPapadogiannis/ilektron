"""The hand-checked doubts on a station's position or address (ADR 0033).

The worker keeps them as open ``data_quality_issues`` from ``config/position_doubts.yaml``
and closes one by itself when the feed changes the point or the address it was checked
against. The read path asks only for the open ones:

- ``position``: the pin is not where the station is (it is far from its own address).
  The station is shown with the note and left out of every automatic pick (the rank, the
  handover plan, the itinerary's stops, the handover points' counts), since a driver sent
  there by us would reach the wrong place.
- ``address``: the pin is right but the address or the town the operator states is not.
  The station is shown with the softer note and ranked as usual.

Both fragments below take the SQL expression of the location's id, e.g. ``l.id``, from
the code that builds the statement, never from a request: they hold no value, so S608's
concern (a value spliced into SQL) does not arise.
"""

from __future__ import annotations

from ilektron_api.domain.ranking.rank import Doubt
from ilektron_db.models.quality import ADDRESS_DOUBT, POSITION_DOUBT

__all__ = ["DOUBT_DESCRIPTION", "Doubt", "doubt_column", "no_position_doubt"]

DOUBT_DESCRIPTION = (
    "A hand-checked doubt on what the operator states (ADR 0033). position: the point is"
    " not where the station is, so the station is left out of automatic picks. address:"
    " the point is right but the address or the town is not. Null when there is none;"
    " position wins when both are open."
)


def doubt_column(location_id: str) -> str:
    """``position``, ``address`` or NULL: the location's open doubt, position first."""
    return f"""(
        SELECT CASE WHEN bool_or(q.kind = '{POSITION_DOUBT}') THEN 'position'
                    WHEN bool_or(q.kind = '{ADDRESS_DOUBT}') THEN 'address' END
        FROM data_quality_issues q
        WHERE q.resolved_at IS NULL AND q.entity_type = 'location'
          AND q.kind IN ('{POSITION_DOUBT}', '{ADDRESS_DOUBT}')
          AND q.entity_id = {location_id}
    )"""  # noqa: S608 (constants and a column name, no value)


def no_position_doubt(location_id: str) -> str:
    """True unless the location's point is in open doubt."""
    return f"""NOT EXISTS (
        SELECT FROM data_quality_issues q
        WHERE q.resolved_at IS NULL AND q.entity_type = 'location'
          AND q.kind = '{POSITION_DOUBT}' AND q.entity_id = {location_id}
    )"""
