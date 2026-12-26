"""Lets the order simulator rest when nothing is happening.

The simulator advances order stages once a second. Asking the database that often keeps a
scale-to-zero database (Neon free tier) awake all day and burns its monthly compute hours, so the
loop only queries while an order could still be in flight: just after start-up (to finish orders
from before a restart) and for a while after each order is placed. Order status is also derived
from the clock whenever an order is read, so a resting simulator never shows a wrong status.
"""

import time

GRACE_SECONDS = 1800.0  # far longer than any simulated delivery (about 1-2 real minutes)

_awake_until = time.monotonic() + GRACE_SECONDS


def poke() -> None:
    """An order was placed: keep the simulator busy for a while."""
    global _awake_until
    _awake_until = time.monotonic() + GRACE_SECONDS


def is_busy() -> bool:
    return time.monotonic() < _awake_until
