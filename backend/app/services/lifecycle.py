"""Order lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED.

The status is a pure function of time. At placement we compute a planned time for every stage;
the status at any moment is the latest stage whose planned time has passed. That keeps the
simulator deterministic, restart-safe and testable (pass any `now`). The background loop
only *persists* what the clock already decided.

Simulated minutes are compressed by `time_scale`: with scale 30, one simulated minute lasts
2 real seconds, so a 35-minute delivery finishes in about 70 seconds (good for demos and tests).
"""

from datetime import datetime, timedelta

PLACED = "PLACED"
ACCEPTED = "ACCEPTED"
PREPARING = "PREPARING"
OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
DELIVERED = "DELIVERED"
CANCELLED = "CANCELLED"

STAGES = (PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED)
ALL_STATUSES = (*STAGES, CANCELLED)
ACTIVE_STATUSES = (PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY)
# An order can be cancelled until the rider has picked it up.
CANCELLABLE = (PLACED, ACCEPTED, PREPARING)

ACCEPT_AFTER_MINUTES = 1  # restaurant accepts 1 simulated minute after placement
PREPARE_AFTER_MINUTES = 2  # kitchen starts 2 simulated minutes after placement


def total_sim_minutes(prep_minutes: int, travel_minutes: int) -> int:
    """Simulated minutes from placement to delivery (this is the ETA shown to the user)."""
    return PREPARE_AFTER_MINUTES + prep_minutes + travel_minutes


def build_schedule(
    placed_at: datetime, prep_minutes: int, travel_minutes: int, time_scale: float
) -> dict[str, datetime]:
    """Planned real-world time for every stage of one order."""

    def at(sim_minutes: float) -> datetime:
        return placed_at + timedelta(seconds=sim_minutes * 60 / time_scale)

    prepared_at = PREPARE_AFTER_MINUTES + prep_minutes
    return {
        PLACED: placed_at,
        ACCEPTED: at(ACCEPT_AFTER_MINUTES),
        PREPARING: at(PREPARE_AFTER_MINUTES),
        OUT_FOR_DELIVERY: at(prepared_at),
        DELIVERED: at(prepared_at + travel_minutes),
    }


def stages_reached(schedule: dict[str, datetime], now: datetime) -> list[str]:
    """Every stage whose planned time is <= now, in order."""
    return [stage for stage in STAGES if schedule[stage] <= now]


def status_at(schedule: dict[str, datetime], now: datetime) -> str:
    return stages_reached(schedule, now)[-1]


def remaining_sim_minutes(schedule: dict[str, datetime], now: datetime, time_scale: float) -> int:
    """Simulated minutes still to go before delivery (0 once delivered)."""
    seconds = (schedule[DELIVERED] - now).total_seconds()
    if seconds <= 0:
        return 0
    return round(seconds * time_scale / 60)