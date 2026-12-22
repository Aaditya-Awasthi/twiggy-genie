from datetime import UTC, datetime, timedelta

import pytest

from app.services import lifecycle as lc

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SCALE = 30  # one simulated minute = 2 real seconds


def sched(prep=15, travel=20):
    return lc.build_schedule(T0, prep, travel, SCALE)


def test_schedule_times_follow_the_simulated_minutes():
    s = sched(prep=15, travel=20)
    assert s[lc.PLACED] == T0
    assert s[lc.ACCEPTED] == T0 + timedelta(seconds=2)  # 1 sim minute
    assert s[lc.PREPARING] == T0 + timedelta(seconds=4)  # 2 sim minutes
    assert s[lc.OUT_FOR_DELIVERY] == T0 + timedelta(seconds=34)  # 2 + 15 sim minutes
    assert s[lc.DELIVERED] == T0 + timedelta(seconds=74)  # 2 + 15 + 20 sim minutes


def test_stages_are_strictly_ordered_for_any_input():
    for prep in (10, 30):
        for travel in (5, 90):
            s = sched(prep, travel)
            times = [s[stage] for stage in lc.STAGES]
            assert times == sorted(times)
            assert len(set(times)) == len(times)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (-1, None),  # before it was placed (can't happen, but must not crash)
        (0, lc.PLACED),
        (1.9, lc.PLACED),
        (2, lc.ACCEPTED),
        (4, lc.PREPARING),
        (33.9, lc.PREPARING),
        (34, lc.OUT_FOR_DELIVERY),
        (73.9, lc.OUT_FOR_DELIVERY),
        (74, lc.DELIVERED),
        (10_000, lc.DELIVERED),
    ],
)
def test_status_at(seconds, expected):
    s = sched()
    now = T0 + timedelta(seconds=seconds)
    if expected is None:
        assert lc.stages_reached(s, now) == []
    else:
        assert lc.status_at(s, now) == expected


def test_a_late_check_reports_every_stage_passed():
    s = sched()
    assert lc.stages_reached(s, T0 + timedelta(seconds=40)) == [
        lc.PLACED,
        lc.ACCEPTED,
        lc.PREPARING,
        lc.OUT_FOR_DELIVERY,
    ]


def test_remaining_minutes_count_down_to_zero():
    s = sched(prep=15, travel=20)
    assert lc.total_sim_minutes(15, 20) == 37
    assert lc.remaining_sim_minutes(s, T0, SCALE) == 37
    assert lc.remaining_sim_minutes(s, T0 + timedelta(seconds=40), SCALE) == 17
    assert lc.remaining_sim_minutes(s, T0 + timedelta(seconds=74), SCALE) == 0
    assert lc.remaining_sim_minutes(s, T0 + timedelta(days=1), SCALE) == 0


def test_cancellable_statuses():
    assert lc.CANCELLABLE == (lc.PLACED, lc.ACCEPTED, lc.PREPARING)
    assert lc.OUT_FOR_DELIVERY not in lc.CANCELLABLE
    assert lc.DELIVERED not in lc.CANCELLABLE
