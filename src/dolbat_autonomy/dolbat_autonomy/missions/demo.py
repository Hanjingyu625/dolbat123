"""Exercise the full pipeline on the dedicated synthetic image topic."""
from ..navigation.velocity import Velocity
from ..perception.stripe import stripe_offset
from .base import Mission


class Demo(Mission):
    inputs = ('demo',)

    def step(self, frames):
        offset = stripe_offset(frames['demo'].pixels)
        if offset is None:
            return Velocity()
        return Velocity(linear_mps=0.10, angular_rps=-0.45 * offset)
