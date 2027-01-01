"""Pure joystick and track calculations, independent of ROS and motor protocols."""
from dataclasses import dataclass
from math import isfinite


def positive(value):
    if not isfinite(value) or value <= 0:
        raise ValueError(f'Expected a finite positive parameter, got {value}')
    return value


def mix(linear, angular, separation, limit):
    """Differential drive with common scaling to preserve turn curvature."""
    half_delta = angular * positive(separation) / 2
    left, right = linear - half_delta, linear + half_delta
    if not all(map(isfinite, (left, right))):
        return 0.0, 0.0
    scale = max(1.0, max(abs(left), abs(right)) / positive(limit))
    return left / scale, right / scale


@dataclass(frozen=True)
class Mapping:
    forward: int = 1
    turn: int = 2
    drive: int = 9
    arm: int = 10
    previous: int = 13
    next_joint: int = 14


class Pad:
    """Require neutral release at startup, after a timeout, or after conflicting input."""

    def __init__(self, mapping, count):
        if count < 1 or min(vars(mapping).values()) < 0:
            raise ValueError('Check joint count and gamepad indices')
        self.mapping = mapping
        self.count = count
        self.selected = 0
        self.reset()

    def reset(self):
        self.mode = 'locked'
        self.step = 0
        return 0.0, 0.0, [0.0] * self.count

    def read(self, axes, buttons):
        m = self.mapping
        try:
            speed, turn = axes[m.forward], axes[m.turn]
            drive, arm, prev, nxt = (
                buttons[i] for i in (m.drive, m.arm, m.previous, m.next_joint))
        except IndexError:
            return self.reset()
        if not all(-1 <= x <= 1 for x in (speed, turn)) or (drive and arm):
            return self.reset()
        jog = [0.0] * self.count
        if not drive and not arm:
            self.mode = 'ready' if speed == turn == 0 else 'locked'
            self.step = 0
            return 0.0, 0.0, jog
        mode = 'drive' if drive else 'arm'
        if self.mode not in ('ready', mode):
            return self.reset()
        self.mode = mode
        if drive:
            return speed, turn, jog
        step = int(nxt) - int(prev)
        if step and not self.step and speed == 0:
            self.selected = (self.selected + step) % self.count
        self.step = step
        if not prev and not nxt:
            jog[self.selected] = speed
        return 0.0, 0.0, jog
