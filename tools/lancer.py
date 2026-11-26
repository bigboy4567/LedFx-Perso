"""Launch LedFx from the sources with the iCUE bridge, all in this one console window.

The bridge runs hidden in the same console and lives and dies with LedFx: it is put in a
Windows job object that ends every process in it when this launcher goes, even when the
window is closed, and that includes the process the bridge restarts itself into when iCUE
hangs. The browser is opened through the desktop shell, so that it is not an elevated
browser if this runs as administrator.

Used by lancer_ledfx.bat. Nothing here needs administrator rights, but iCUE and the bridge
need the same ones: the batch file runs as administrator only when ADMIN=1 is set in it, for
an iCUE that runs as administrator.
"""

import argparse
import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_SCRIPT = ROOT / "icue_bridge" / "lancer_bridge.bat"
BRIDGE_LOG = ROOT / "icue_bridge" / "ledfx_icue_bridge.log"
# Tells lancer_bridge.bat it shares our window: no title change, no pause
EMBEDDED = "LEDFX_EMBEDDED"
# How long to wait for the bridge's port, and for LedFx's before opening the browser (seconds)
BRIDGE_WAIT = 25
LEDFX_WAIT = 120

KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMITS = 9


class _BasicLimits(ctypes.Structure):
    _fields_ = (
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    )


class _IoCounters(ctypes.Structure):
    _fields_ = tuple(
        (name, ctypes.c_uint64)
        for name in (
            "ReadOperationCount",
            "WriteOperationCount",
            "OtherOperationCount",
            "ReadTransferCount",
            "WriteTransferCount",
            "OtherTransferCount",
        )
    )


class _ExtendedLimits(ctypes.Structure):
    _fields_ = (
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    )


class KillOnCloseJob:
    """A Windows job object that ends all its processes when it is closed, or when the
    process that made it ends, however that happens."""

    def __init__(self) -> None:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
        kernel.SetInformationJobObject.argtypes = (
            wintypes.HANDLE,
            ctypes.c_int,
            wintypes.LPVOID,
            wintypes.DWORD,
        )
        kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel = kernel
        self._handle = kernel.CreateJobObjectW(None, None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(
            self._handle, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)
        ):
            raise ctypes.WinError(ctypes.get_last_error())

    def add(self, process: subprocess.Popen[bytes]) -> None:
        # The Popen handle is a number-like object on Windows
        if not self._kernel.AssignProcessToJobObject(
            self._handle,
            int(process._handle),  # type: ignore[attr-defined]
        ):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self) -> None:
        if self._handle:
            self._kernel.CloseHandle(self._handle)
            self._handle = None


def tcp_listening(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def udp_taken(port: int, netstat: str) -> bool:
    """Whether the output of `netstat -ano -p UDP` shows a socket on the port."""
    for line in netstat.splitlines():
        parts = line.split()
        if len(parts) > 1 and parts[0] == "UDP" and parts[1].endswith(f":{port}"):
            return True
    return False


def udp_in_use(port: int) -> bool:
    """Whether a UDP socket is bound to the port. netstat answers in the console's own code
    page (the accents of a French Windows are not cp1252), so it is read as bytes and only its
    ASCII part, the addresses, matters. When it cannot be asked, nothing is taken to be there."""
    try:
        listing = subprocess.run(
            ["netstat", "-ano", "-p", "UDP"], capture_output=True, check=False
        ).stdout
    except OSError:
        return False
    return udp_taken(port, (listing or b"").decode("latin-1"))


def bridge_command(mode: str, script: Path = BRIDGE_SCRIPT) -> str:
    """The command line that runs the bridge's launcher script (cmd's own quoting rules)."""
    return f'cmd.exe /d /s /c ""{script}" --mode {mode}"'


def start_bridge(
    mode: str, job: KillOnCloseJob | None, script: Path = BRIDGE_SCRIPT
) -> subprocess.Popen[bytes]:
    """The bridge, hidden in this console: its own output goes to its log file."""
    process = subprocess.Popen(
        bridge_command(mode, script),
        env={**os.environ, EMBEDDED: "1"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if job is not None:
        job.add(process)
    return process


def wait_for(check: Callable[[], bool], seconds: float, pause: float = 0.5) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(pause)
    return False


def report_bridge(port: int) -> None:
    if wait_for(lambda: udp_in_use(port), BRIDGE_WAIT):
        print("Passerelle iCUE : prete.", flush=True)
    else:
        print(
            "Passerelle iCUE : ne repond pas (iCUE lance, SDK active, memes droits ?)."
            f"\n  Details : {BRIDGE_LOG}"
            f"\n  Pour voir l'erreur : {BRIDGE_SCRIPT}",
            flush=True,
        )


def open_when_up(port: int) -> None:
    """Open the web interface once LedFx answers, through the desktop shell."""
    if wait_for(lambda: tcp_listening(port), LEDFX_WAIT):
        subprocess.Popen(["explorer.exe", f"http://localhost:{port}"])


def ledfx_command(args: argparse.Namespace, rest: Sequence[str]) -> list[str]:
    return [
        sys.executable,
        "-m",
        "ledfx",
        "-c",
        args.config,
        "-p",
        str(args.port),
        "--port_secure",
        str(args.port_secure),
        # No reports to LedFx's Sentry, no update check
        "--offline",
        *rest,
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--config", required=True, help="LedFx's config folder")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--port-secure", type=int, required=True)
    parser.add_argument(
        "--bridge",
        choices=("unique", "group", "fusion"),
        help="start the iCUE bridge in this mode",
    )
    parser.add_argument("--bridge-port", type=int, default=6477)
    parser.add_argument("--no-browser", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args, rest = build_parser().parse_known_args(argv)
    if tcp_listening(args.port):
        print(
            f"LedFx tourne deja sur le port {args.port} : ouverture de l'interface web."
        )
        if not args.no_browser:
            subprocess.Popen(["explorer.exe", f"http://localhost:{args.port}"])
        return 0

    job = KillOnCloseJob() if sys.platform == "win32" else None
    try:
        if args.bridge:
            try:
                if udp_in_use(args.bridge_port):
                    print("La passerelle iCUE tourne deja.")
                else:
                    print(
                        f"Passerelle iCUE (mode {args.bridge}) lancee dans cette fenetre."
                    )
                    start_bridge(args.bridge, job)
                    threading.Thread(
                        target=report_bridge, args=(args.bridge_port,), daemon=True
                    ).start()
            except Exception as error:  # noqa: BLE001
                # The bridge is a help: LedFx starts whatever happens to it
                print(
                    f"Passerelle iCUE non lancee ({error}) : LedFx demarre sans elle."
                )
        # With no argument of its own LedFx opens its interface; with some, they replace that
        if not rest and not args.no_browser:
            threading.Thread(
                target=open_when_up, args=(args.port,), daemon=True
            ).start()
        ledfx = subprocess.Popen(ledfx_command(args, rest))
        while True:
            try:
                return ledfx.wait()
            except KeyboardInterrupt:
                # The same Ctrl+C reached LedFx: wait for it to shut down
                continue
    finally:
        if job is not None:
            job.close()


if __name__ == "__main__":
    sys.exit(main())
