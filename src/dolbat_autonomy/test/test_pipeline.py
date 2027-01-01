"""Offline tests for mission development without hardware or a running ROS graph."""
from math import inf, nan

import numpy as np
import pytest

from dolbat_autonomy.missions import MISSIONS
from dolbat_autonomy.navigation.velocity import Velocity
from dolbat_autonomy.perception.frames import Frame, check_frames, depth_metres


def test_depth_units_and_invalid_pixels():
    raw = np.array([0, 250, 1500], dtype=np.uint16)
    depth = depth_metres(raw, '16UC1')
    assert np.isnan(depth[0])
    np.testing.assert_allclose(depth[1:], [0.25, 1.5])
    assert raw[1] == 250
    depth = depth_metres(np.array([0.8, -1, nan, inf]), '32FC1')
    assert depth[0] == pytest.approx(0.8)
    assert np.isnan(depth[1:]).all()
    with pytest.raises(ValueError):
        depth_metres(raw, 'rgb8')


def test_multi_camera_age_and_skew():
    frames = {}
    now = 1_000_000_000

    def check():
        return check_frames(('rgb', 'depth'), frames, now, 0.25, 0.1)

    frames['rgb'] = Frame(now, np.zeros(1))
    assert check() == 'waiting:depth'
    frames['depth'] = Frame(now - 300_000_000, np.zeros(1))
    assert check() == 'stale:depth'
    frames['depth'] = Frame(now + 1, np.zeros(1))
    assert check() == 'stale:depth'
    frames['depth'] = Frame(now - 150_000_000, np.zeros(1))
    assert check() == 'unsynced'
    frames['depth'] = Frame(now - 30_000_000, np.zeros(1))
    assert check() is None


def test_velocity_limits():
    assert Velocity(-1, 5).limited(0.2, 0.6) == Velocity(-0.2, 0.6)
    with pytest.raises(ValueError):
        Velocity(nan, 0).limited(0.2, 0.6)


def test_demo_turns_towards_stripe_and_stops_when_lost():
    demo = MISSIONS['demo']()
    image = np.zeros((20, 40, 3), dtype=np.uint8)
    frames = {'demo': Frame(123, image)}
    assert demo.step(frames) == Velocity()
    image[:, 4:8] = 255
    assert demo.step(frames).angular_rps > 0
    frames['demo'] = Frame(124, image[:, ::-1])
    assert demo.step(frames).angular_rps < 0
    image[:] = 255
    assert demo.step(frames) == Velocity()


def test_competition_missions_are_separate_from_demo():
    for key in ('spring', 'summer', 'autumn', 'winter', 'following'):
        mission = MISSIONS[key]()
        assert mission.inputs and 'demo' not in mission.inputs
