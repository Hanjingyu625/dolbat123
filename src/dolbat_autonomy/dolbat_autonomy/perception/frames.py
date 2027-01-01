"""Latest images indexed by logical camera name. No ROS nodes needed for unit tests."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Frame:
    stamp_ns: int
    pixels: np.ndarray  # BGR uint8 or depth in metres (float32, NaN for invalid)


def depth_metres(pixels, encoding):
    if encoding not in ('16UC1', '32FC1'):
        raise ValueError(f'Unsupported depth encoding {encoding}')
    depth = pixels.astype(np.float32)
    if encoding == '16UC1':
        depth *= 0.001
    depth[~np.isfinite(depth) | (depth <= 0)] = np.nan
    return depth


def check_frames(required, frames, now_ns, timeout_s, skew_s):
    stamps = []
    for key in required:
        frame = frames.get(key)
        if frame is None:
            return f'waiting:{key}'
        if not 0 <= now_ns - frame.stamp_ns < timeout_s * 1e9:
            return f'stale:{key}'
        stamps.append(frame.stamp_ns)
    if stamps and max(stamps) - min(stamps) > skew_s * 1e9:
        return 'unsynced'
    return None
