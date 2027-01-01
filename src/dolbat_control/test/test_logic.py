from math import inf, nan

import pytest

from dolbat_control.logic import Mapping, Pad, mix


def test_tracks():
    assert mix(0.3, 0, 0.5, 0.5) == (0.3, 0.3)
    assert mix(0, 1, 0.5, 0.5) == (-0.25, 0.25)
    assert mix(0.5, 1, 0.5, 0.5) == pytest.approx((1 / 6, 0.5))
    assert mix(-0.5, -1, 0.5, 0.5) == pytest.approx((-1 / 6, -0.5))
    assert mix(nan, 0, 0.5, 0.5) == (0, 0)
    assert mix(0, inf, 0.5, 0.5) == (0, 0)
    with pytest.raises(ValueError):
        mix(0, 0, 0, 1)


def buttons(*pressed):
    return [int(i in pressed) for i in range(15)]


STOP = (0, 0, [0, 0])


def test_drive_interlock():
    pad = Pad(Mapping(), 2)
    assert pad.read([0, 1, 0], buttons(9)) == STOP
    pad.read([0] * 3, buttons())
    assert pad.read([0, 1, -1], buttons(9)) == (1, -1, [0, 0])
    assert pad.read([0, 1, 0], buttons(9, 10)) == STOP
    assert pad.read([0, 1, 0], buttons(9)) == STOP
    pad.read([0] * 3, buttons())
    assert pad.read([0, nan, 0], buttons(9)) == STOP
    assert pad.read([], []) == STOP


def test_arm_selection_is_edge_triggered():
    pad = Pad(Mapping(), 2)
    pad.read([0] * 3, buttons())
    for _ in range(3):
        assert pad.read([0] * 3, buttons(10, 14)) == STOP
    assert pad.read([0, 1, 1], buttons(10)) == (0, 0, [0, 1])
    assert pad.read([0, 1, 1], buttons(9)) == STOP
    pad.reset()
    assert pad.read([0, 1, 0], buttons(10)) == STOP
