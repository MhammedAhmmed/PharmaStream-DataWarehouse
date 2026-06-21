import time
from datetime import datetime, timedelta


class SimClock:
    def __init__(self, start_date: datetime, seconds_per_day: float = 10.0):
        """
        Args:
            start_date:       The simulated start date.
            seconds_per_day:  How many real seconds equal one simulated day.
                              Lower  → faster simulation (e.g. 2.0 = very fast).
                              Higher → slower simulation (e.g. 60.0 = one real minute per day).
                              Default 10.0 keeps production and order streams
                              fast enough to see results while staying readable.
        """
        if seconds_per_day <= 0:
            raise ValueError("seconds_per_day must be positive")

        self.current_date: datetime = start_date
        self.seconds_per_day: float = seconds_per_day
        self._last_tick: float = time.time()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def maybe_advance(self) -> bool:
        """
        Call once per main-loop iteration.

        Returns True (and advances the date) every time a full simulated day
        has elapsed in real time. Handles the edge case where the loop is
        slower than expected and multiple days need to be advanced at once.
        """
        now = time.time()
        elapsed = now - self._last_tick
        days_elapsed = int(elapsed // self.seconds_per_day)

        if days_elapsed >= 1:
            self.current_date += timedelta(days=days_elapsed)
            # Move the reference point forward by exactly the elapsed whole days
            # so fractional seconds carry over correctly to the next tick.
            self._last_tick += days_elapsed * self.seconds_per_day
            return True

        return False

    def date_str(self) -> str:
        """Return the current simulated date as 'YYYY-MM-DD'."""
        return self.current_date.strftime("%Y-%m-%d")

    def __repr__(self) -> str:
        return (
            f"SimClock(current={self.date_str()}, "
            f"seconds_per_day={self.seconds_per_day})"
        )