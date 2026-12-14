"""Lightweight PostgreSQL log tailer for the Windows Terminal DB tab.

Replaces PowerShell ``Get-Content -Wait`` to cut idle memory overhead while
continuously streaming PostgreSQL startup and query logs inside a dedicated
Windows Terminal tab.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Final, Optional, Sequence

_POLL_INTERVAL_SECONDS: Final[float] = 0.5
_MAX_TAIL_LINES: Final[int] = 5000
_DEFAULT_TAIL_LINES: Final[int] = 30


def _read_last_lines(path: Path, max_lines: int) -> tuple[list[str], int]:
    """Read up to ``max_lines`` trailing lines and return lines plus byte offset.

    Args:
        path: Absolute or relative path to the UTF-8 log file.
        max_lines: Maximum number of trailing lines to display (`>= 0`).

    Returns:
        Tuple of `(lines, byte_offset)` where `byte_offset` marks the end of
        the file at read time so subsequent polling only reads newly appended
        content.

    Raises:
        ValueError: If `max_lines` is negative or exceeds `_MAX_TAIL_LINES`.
        OSError: If reading the existing file fails unexpectedly.
    """
    if max_lines < 0 or max_lines > _MAX_TAIL_LINES:
        raise ValueError(f"tail lines must be between 0 and {_MAX_TAIL_LINES}, got {max_lines}")

    with path.open("r", encoding="utf-8", errors="replace") as handle:
        if max_lines == 0:
            handle.seek(0, os.SEEK_END)
            return [], handle.tell()
        lines = handle.readlines()
        offset = handle.tell()
    return lines[-max_lines:], offset


def _build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for ``tail_pg_log.py``.

    Returns:
        Configured `ArgumentParser` expecting a log file path and optional
        `--tail` / `--poll-interval` / `--once` flags.
    """
    parser = argparse.ArgumentParser(description="Stream PostgreSQL log file cleanly in UTF-8.")
    parser.add_argument("log_path", help="Path to the PostgreSQL log file.")
    parser.add_argument(
        "--tail",
        type=int,
        default=_DEFAULT_TAIL_LINES,
        help=f"Number of trailing lines to show initially (0..{_MAX_TAIL_LINES}).",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=_POLL_INTERVAL_SECONDS,
        help="Polling interval in seconds while waiting for new log lines (> 0).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Print trailing lines once and exit immediately instead of following.",
    )
    return parser


def stream_log_file(
    log_path: Path,
    *,
    tail_lines: int = _DEFAULT_TAIL_LINES,
    poll_interval: float = _POLL_INTERVAL_SECONDS,
    once: bool = False,
) -> int:
    """Stream existing trailing lines and optionally follow appended log output.

    Args:
        log_path: Target log file path to read and follow.
        tail_lines: Number of trailing lines to display on startup (`0..5000`).
        poll_interval: Seconds between file size/read polls (`> 0`).
        once: When `True`, print initial trailing lines and return immediately.

    Returns:
        Exit code `0` on clean exit or interrupt, `2` on invalid parameters.

    Raises:
        OSError: Propagates unrecoverable filesystem errors other than missing
            file before initial creation.
    """
    if tail_lines < 0 or tail_lines > _MAX_TAIL_LINES:
        print(
            f"[PG-LOG] Error: --tail must be between 0 and {_MAX_TAIL_LINES} (got {tail_lines}).",
            file=sys.stderr,
        )
        return 2
    if poll_interval <= 0 or poll_interval > 60:
        print(
            f"[PG-LOG] Error: --poll-interval must be in (0, 60] seconds (got {poll_interval}).",
            file=sys.stderr,
        )
        return 2

    offset = 0
    announced_waiting = False

    if log_path.exists():
        initial_lines, offset = _read_last_lines(log_path, tail_lines)
        for line in initial_lines:
            sys.stdout.write(line)
        sys.stdout.flush()
    elif once:
        print(f"[PG-LOG] Waiting: log file not found yet at {log_path}", file=sys.stderr)
        return 1
    else:
        print(f"[PG-LOG] Waiting for PostgreSQL log file: {log_path} ...")
        sys.stdout.flush()
        announced_waiting = True

    if once:
        return 0

    try:
        while True:
            if not log_path.exists():
                time.sleep(poll_interval)
                continue

            current_size = log_path.stat().st_size
            # Reset offset when PostgreSQL recreates or truncates the log file.
            if current_size < offset:
                offset = 0

            if current_size > offset or announced_waiting:
                announced_waiting = False
                with log_path.open("r", encoding="utf-8", errors="replace") as handle:
                    handle.seek(offset)
                    chunk = handle.read()
                    offset = handle.tell()
                if chunk:
                    sys.stdout.write(chunk)
                    sys.stdout.flush()

            time.sleep(poll_interval)
    except KeyboardInterrupt:
        print("\n[PG-LOG] Stopped watching PostgreSQL log.")
        return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for streaming the PostgreSQL log file.

    Args:
        argv: Optional argument list overriding `sys.argv[1:]`.

    Returns:
        Process exit status code (`0` success, `1` I/O/missing file in `--once`,
        `2` invalid CLI usage).
    """
    parser = _build_parser()
    args = parser.parse_args(argv)
    raw_path = str(args.log_path).strip()
    if not raw_path or "\x00" in raw_path:
        print("[PG-LOG] Error: log_path must be a non-empty valid path.", file=sys.stderr)
        return 2

    target = Path(raw_path)
    if target.exists() and target.is_dir():
        print(f"[PG-LOG] Error: log_path points to a directory: {target}", file=sys.stderr)
        return 2

    try:
        return stream_log_file(
            target,
            tail_lines=int(args.tail),
            poll_interval=float(args.poll_interval),
            once=bool(args.once),
        )
    except OSError as exc:
        print(f"[PG-LOG] I/O error reading {target}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
