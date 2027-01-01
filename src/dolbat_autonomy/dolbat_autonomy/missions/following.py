"""동행 구간 개발 시작점. 실제 장착 위치에 맞춰 inputs를 수정한다."""
from .base import Mission


class Following(Mission):
    inputs = ('d455', 'd455_depth')

    def step(self, frames):
        # frames["d455"].pixels 에서 BGR 영상을 읽고 Velocity를 반환한다.
        return None
