"""여름 구간 개발 시작점. 실제 장착 위치에 맞춰 inputs를 수정한다."""
from .base import Mission


class Summer(Mission):
    inputs = ('d435i', 'd435i_depth')

    def step(self, frames):
        # frames["d435i"].pixels 에서 BGR 영상을 읽고 Velocity를 반환한다.
        return None
