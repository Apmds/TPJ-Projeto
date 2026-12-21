import time


class Timer:
    """A countdown on the monotonic clock. A new timer has already run out."""

    def __init__(self, seconds: float = 0.0):
        self.start(seconds)

    def start(self, seconds: float) -> None:
        self.end = time.monotonic() + seconds

    @property
    def seconds_left(self) -> float:
        return max(0.0, self.end - time.monotonic())

    @property
    def expired(self) -> bool:
        return time.monotonic() >= self.end