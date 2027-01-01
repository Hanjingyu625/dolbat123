"""Base motion in the ROS base_link convention."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Velocity:
    linear_mps: float = 0.0
    angular_rps: float = 0.0

    def limited(self, linear_limit, angular_limit):
        if not isfinite(self.linear_mps) or not isfinite(self.angular_rps):
            raise ValueError('Non-finite motion requested')
        return Velocity(
            float(max(-linear_limit, min(linear_limit, self.linear_mps))),
            float(max(-angular_limit, min(angular_limit, self.angular_rps))),
        )
