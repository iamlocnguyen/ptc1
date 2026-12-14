"""Detached and no-window subprocess launcher for Windows batch scripts.

Prevents background daemons (``pg_ctl.exe`` / ``postgres.exe``) from inheriting
the caller's Windows Terminal ConPTY handles (which would keep the launcher
window open forever) and prevents console-subsystem GUI hosts
(``emulator.exe`` / ``qemu-system-x86_64.exe``) from opening a stray console
window alongside the main Windows Terminal tabs.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Final, Optional, Sequence

_CREATE_NEW_PROCESS_GROUP: Final[int] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
_DETACHED_PROCESS: Final[int] = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
_CREATE_NO_WINDOW: Final[int] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def _build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for ``launch_detached.py``.

    Returns:
        Configured `ArgumentParser` supporting ``--mode``, ``--wait``,
        ``--log``, and the target command after ``--``.
    """
    parser = argparse.ArgumentParser(description="Launch a Windows command detached or without a console window.")
    parser.add_argument(
        "--mode",
        choices=("detached", "no-window"),
        required=True,
        help="'detached' runs without inheriting handles; 'no-window' suppresses console windows for child GUI hosts.",
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Wait for the child process to finish and return its exit code.",
    )
    parser.add_argument(
        "--log",
        default=None,
        help="Optional log file path capturing stdout and stderr (defaults to devnull).",
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="Executable and arguments to run (prefix with '--' if flags overlap).",
    )
    return parser


def launch_command(
    command: Sequence[str],
    *,
    mode: str,
    wait: bool = False,
    log_path: Optional[Path] = None,
) -> int:
    """Run ``command`` detached from caller console handles or without a console window.

    Args:
        command: Non-empty executable and argument sequence.
        mode: Either ``"detached"`` (`DETACHED_PROCESS`) or ``"no-window"``
            (`CREATE_NO_WINDOW`). On Windows, these two flags are mutually
            exclusive in `CreateProcess`.
        wait: When `True`, block until completion and return the child exit code.
        log_path: Optional file path for redirected stdout/stderr; uses
            `os.devnull` when omitted.

    Returns:
        Child exit code when `wait=True`, `0` immediately after spawning when
        `wait=False`, or `2` on invalid arguments.

    Raises:
        OSError: Propagates executable-not-found or permission errors cleanly
            to the CLI caller.
    """
    if not command:
        print("[LAUNCH] Error: missing target command.", file=sys.stderr)
        return 2
    exe = command[0].strip()
    if not exe or "\x00" in exe:
        print("[LAUNCH] Error: invalid executable path.", file=sys.stderr)
        return 2
    if mode not in ("detached", "no-window"):
        print(f"[LAUNCH] Error: unsupported mode '{mode}'.", file=sys.stderr)
        return 2

    if os.name == "nt":
        # Windows CreateProcess forbids combining DETACHED_PROCESS and CREATE_NO_WINDOW.
        mode_flag = _DETACHED_PROCESS if mode == "detached" else _CREATE_NO_WINDOW
        creation_flags = _CREATE_NEW_PROCESS_GROUP | mode_flag
    else:
        creation_flags = 0

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        out_target = log_path
        out_mode = "wb"
    else:
        out_target = Path(os.devnull)
        out_mode = "wb"

    with open(os.devnull, "rb") as stdin_handle, open(out_target, out_mode) as stdout_handle:
        if wait:
            completed = subprocess.run(
                list(command),
                stdin=stdin_handle,
                stdout=stdout_handle,
                stderr=subprocess.STDOUT,
                close_fds=True,
                creationflags=creation_flags,
            )
            return int(completed.returncode)

        subprocess.Popen(
            list(command),
            stdin=stdin_handle,
            stdout=stdout_handle,
            stderr=subprocess.STDOUT,
            close_fds=True,
            creationflags=creation_flags,
        )
        return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for ``launch_detached.py``.

    Args:
        argv: Optional argument sequence overriding `sys.argv[1:]`.

    Returns:
        `0` on spawn/success, child return code with `--wait`, `1` on OS error,
        or `2` on invalid CLI arguments.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    raw_cmd: list[str] = list(args.command)
    if raw_cmd and raw_cmd[0] == "--":
        raw_cmd = raw_cmd[1:]
    if not raw_cmd:
        print("[LAUNCH] Error: no executable provided after '--'.", file=sys.stderr)
        return 2

    raw_log: Optional[str] = args.log
    log_file: Optional[Path] = None
    if raw_log is not None:
        stripped_log = raw_log.strip()
        if not stripped_log or "\x00" in stripped_log:
            print("[LAUNCH] Error: --log path must be valid and non-empty.", file=sys.stderr)
            return 2
        log_file = Path(stripped_log)

    try:
        return launch_command(
            raw_cmd,
            mode=str(args.mode),
            wait=bool(args.wait),
            log_path=log_file,
        )
    except OSError as exc:
        print(f"[LAUNCH] Failed to start '{raw_cmd[0]}': {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
