"""Register mission classes here so every activation starts with a fresh instance."""
from .autumn import Autumn
from .base import Mission
from .demo import Demo
from .following import Following
from .spring import Spring
from .summer import Summer
from .winter import Winter

MISSIONS = {
    'idle': Mission,
    'spring': Spring,
    'summer': Summer,
    'autumn': Autumn,
    'winter': Winter,
    'following': Following,
    'demo': Demo,
}
