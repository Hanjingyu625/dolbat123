"""Small, deterministic visual cue for the synthetic camera example."""
import numpy as np


def stripe_offset(bgr):
    """Return the horizontal offset in [-1, 1], positive to the right."""
    lower = bgr[bgr.shape[0] // 2:]
    columns = np.flatnonzero((lower.min(axis=2) > 220).mean(axis=0) > 0.5)
    width = bgr.shape[1]
    if not 0 < columns.size < width / 2:
        return None
    return float(2 * columns.mean() / (width - 1) - 1)
