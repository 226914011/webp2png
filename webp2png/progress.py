"""Progress display helpers for the WebP to PNG converter."""

import sys
import time
from typing import Callable, Optional, TextIO, Tuple


def format_eta(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours > 0:
        return "{0}h {1:02d}m {2:02d}s".format(hours, minutes, secs)
    if minutes > 0:
        return "{0}m {1:02d}s".format(minutes, secs)
    return "{0}s".format(secs)


def progress_text(
    done: int,
    total: int,
    elapsed: float,
    width: int = 28,
) -> str:
    if total <= 0:
        return "[----------------------------] 0/0 100% | 0.00 f/s | ETA 0s"

    ratio = done / float(total)
    filled = int(width * ratio)
    if filled > width:
        filled = width
    if filled < 0:
        filled = 0
    bar = "#" * filled + "-" * (width - filled)
    percent = int(ratio * 100)
    if percent > 100:
        percent = 100
    if percent < 0:
        percent = 0

    speed = 0.0
    if elapsed > 0:
        speed = done / elapsed

    remaining = total - done
    if speed > 0 and remaining > 0:
        eta = format_eta(remaining / speed)
    else:
        eta = "0s" if remaining <= 0 else "--"

    return "[{0}] {1}/{2} {3}% | {4:.2f} f/s | ETA {5}".format(
        bar,
        done,
        total,
        percent,
        speed,
        eta,
    )


def write_progress(
    done: int,
    total: int,
    elapsed: float,
    last_length: int,
    stream: Optional[TextIO] = None,
) -> int:
    if stream is None:
        stream = sys.stdout
    text = progress_text(done, total, elapsed)
    padded = text.ljust(last_length)
    stream.write("\r" + padded)
    stream.flush()
    return len(text)


def maybe_write_progress(
    done: int,
    total: int,
    elapsed: float,
    last_length: int,
    last_draw_at: float,
    min_interval: float,
    force: bool = False,
    stream: Optional[TextIO] = None,
) -> Tuple[int, float]:
    now = time.time()
    if force or (now - last_draw_at) >= min_interval:
        new_length = write_progress(
            done, total, elapsed, last_length, stream=stream
        )
        return new_length, now
    return last_length, last_draw_at


def log_status(
    message: str,
    done: int,
    total: int,
    elapsed: float,
    last_length: int,
    last_draw_at: float,
    min_interval: float,
) -> Tuple[int, float]:
    # Move off the progress line, print status, then redraw progress at the bottom.
    sys.stdout.write("\r")
    sys.stdout.flush()
    sys.stdout.write(message + "\n")
    sys.stdout.flush()
    return maybe_write_progress(
        done,
        total,
        elapsed,
        last_length,
        last_draw_at,
        min_interval,
        force=False,
    )


def stream_is_tty(stream: TextIO) -> bool:
    try:
        return bool(stream.isatty())
    except Exception:
        return False


class ProgressReporter:
    """Coordinate live progress with per-file status and error output.

    Only real conversion jobs count toward the bar. On non-TTY streams, or
    when quiet, no carriage returns or padded redraws are ever written.
    """

    def __init__(
        self,
        total: int = 0,
        quiet: bool = False,
        interval: float = 0.1,
        stdout: Optional[TextIO] = None,
        stderr: Optional[TextIO] = None,
        tty: Optional[bool] = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.total = total
        self.quiet = quiet
        self.interval = interval
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        if tty is None:
            tty = stream_is_tty(self.stdout)
        self._tty = bool(tty)
        self._clock = clock
        self.done = 0
        self._active = False
        self._started = False
        self._bar_shown = False
        self._started_at = 0.0
        self._last_draw_at = 0.0
        self._last_length = 0

    @property
    def live(self) -> bool:
        return self._active

    def set_total(self, total: int) -> None:
        self.total = total

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._started_at = self._clock()
        if self._tty and not self.quiet and self.total > 0:
            self._active = True
            self._draw(force=True)

    def _draw(self, force: bool = False) -> None:
        if not self._active:
            return
        now = self._clock()
        if not force and (now - self._last_draw_at) < self.interval:
            return
        elapsed = now - self._started_at
        if elapsed < 0:
            elapsed = 0.0
        self._last_length = write_progress(
            self.done,
            self.total,
            elapsed,
            self._last_length,
            stream=self.stdout,
        )
        self._last_draw_at = now
        self._bar_shown = True

    def _clear_bar(self) -> None:
        if self._bar_shown and self._last_length > 0:
            self.stdout.write("\r" + " " * self._last_length + "\r")
            self.stdout.flush()
            self._bar_shown = False

    def _emit(self, stream: TextIO, message: str) -> None:
        if self._active:
            self._clear_bar()
            stream.write(message + "\n")
            stream.flush()
            self._draw(force=True)
        else:
            stream.write(message + "\n")
            stream.flush()

    def status(self, message: str) -> None:
        if self.quiet:
            return
        self._emit(self.stdout, message)

    def fail(self, message: str) -> None:
        self._emit(self.stderr, message)

    def warning(self, message: str) -> None:
        self._emit(self.stderr, message)

    def advance(self) -> None:
        self.done += 1
        self._draw(force=False)

    def finish(self) -> None:
        if not self._active:
            return
        self._draw(force=True)
        self.stdout.write("\n")
        self.stdout.flush()
        self._active = False
        self._bar_shown = False
