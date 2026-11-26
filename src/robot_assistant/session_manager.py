import time


class SessionManager:
    def __init__(self):
        self.state = "IDLE"          # IDLE, ACTIVE, PAUSED, BREAK
        self.duration_seconds = 0
        self.time_remaining = 0
        self.last_update_time = None
        self.current_subject = None

        # Accumulated study time for current session
        self.total_study_seconds = 0.0
        self.breaks_taken = 0

        # Break support
        self.break_duration_seconds = 5 * 60   # default 5 min
        self.break_remaining = 0

    def start_pomodoro(self, minutes: int, subject: str = None, break_min: int = 5):
        self.state = "ACTIVE"
        self.duration_seconds = minutes * 60
        self.time_remaining = self.duration_seconds
        self.current_subject = subject
        self.last_update_time = time.time()
        self.total_study_seconds = 0.0
        self.breaks_taken = 0
        self.break_duration_seconds = break_min * 60
        self.break_remaining = 0

    def pause(self):
        if self.state == "ACTIVE":
            self._flush_elapsed()
            self.state = "PAUSED"

    def resume(self):
        if self.state == "PAUSED":
            self.state = "ACTIVE"
            self.last_update_time = time.time()
        elif self.state == "BREAK":
            # Skip break early → go back to IDLE (session complete)
            self.state = "IDLE"
            self.break_remaining = 0

    def stop(self):
        """Cleanly stops the session and accumulates elapsed time."""
        if self.state in ("ACTIVE", "PAUSED"):
            self._flush_elapsed()
        self.state = "IDLE"
        self.time_remaining = 0
        self.break_remaining = 0
        self.last_update_time = None

    def skip_break(self):
        """End the break early."""
        if self.state == "BREAK":
            self.state = "IDLE"
            self.break_remaining = 0

    def _flush_elapsed(self):
        """Accumulate elapsed time into total_study_seconds."""
        if self.last_update_time is not None:
            elapsed = time.time() - self.last_update_time
            self.total_study_seconds += elapsed
            self.last_update_time = None

    def get_stats(self) -> dict:
        """Return a snapshot of session statistics."""
        current_elapsed = 0.0
        if self.state == "ACTIVE" and self.last_update_time:
            current_elapsed = time.time() - self.last_update_time
        return {
            "state": self.state,
            "total_study_seconds": self.total_study_seconds + current_elapsed,
            "time_remaining": max(0, self.time_remaining),
            "breaks_taken": self.breaks_taken,
            "current_subject": self.current_subject,
            "is_break": self.state == "BREAK",
            "break_remaining": max(0, self.break_remaining),
            "break_duration_seconds": self.break_duration_seconds,
        }

    def update_tick(self) -> str | None:
        """Call this frequently from main_loop to tick the timer.

        Returns:
            "POMODORO_COMPLETE" — study period ended, break starting
            "BREAK_COMPLETE"    — break ended
            None                — nothing happened
        """
        if self.state == "ACTIVE":
            now = time.time()
            elapsed = now - self.last_update_time
            self.time_remaining -= elapsed
            self.total_study_seconds += elapsed
            self.last_update_time = now

            if self.time_remaining <= 0:
                self.time_remaining = 0
                self.state = "BREAK"
                self.breaks_taken += 1
                self.break_remaining = self.break_duration_seconds
                self.last_update_time = time.time()
                return "POMODORO_COMPLETE"

        elif self.state == "BREAK":
            now = time.time()
            elapsed = now - self.last_update_time
            self.break_remaining -= elapsed
            self.last_update_time = now

            if self.break_remaining <= 0:
                self.break_remaining = 0
                self.state = "IDLE"
                self.last_update_time = None
                return "BREAK_COMPLETE"

        return None
