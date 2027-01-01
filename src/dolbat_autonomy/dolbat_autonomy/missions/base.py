"""A mission is recreated at mode changes and when its camera input expires."""
from collections.abc import Mapping

from ..navigation.velocity import Velocity
from ..perception.frames import Frame


class Mission:
    inputs: tuple[str, ...] = ()

    def step(self, frames: Mapping[str, Frame]) -> Velocity | None:
        """Return None until motion is implemented. The manager then sends zero."""
        return None
