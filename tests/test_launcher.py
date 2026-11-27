"""tools/lancer.py: LedFx and the iCUE bridge in one window, the bridge ending with LedFx."""

from __future__ import annotations

import importlib
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")

NETSTAT = """
Connexions actives

  Proto  Adresse locale         Adresse distante       Etat
  UDP    0.0.0.0:5353           *:*                                    4552
  UDP    127.0.0.1:6477         *:*                                    19236
  UDP    [::]:64770             *:*                                    1204
"""


@pytest.fixture
def lancer(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    sys.modules.pop("lancer", None)
    return importlib.import_module("lancer")


def test_the_bridge_is_seen_on_its_udp_port_and_only_on_that_port(
    lancer: ModuleType,
) -> None:
    assert lancer.udp_taken(6477, NETSTAT)
    assert lancer.udp_taken(5353, NETSTAT)
    assert not lancer.udp_taken(647, NETSTAT)
    # 64770 is another port, even though it ends the same way
    assert not lancer.udp_taken(4770, NETSTAT)
    assert not lancer.udp_taken(6477, "")


def test_a_running_ledfx_is_seen_on_its_port(lancer: ModuleType) -> None:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert lancer.tcp_listening(port)
    assert not lancer.tcp_listening(port)


def test_the_bridge_command_quotes_the_script_the_way_cmd_wants(
    lancer: ModuleType,
) -> None:
    script = Path("C:/Mon dossier/icue_bridge/lancer_bridge.bat")
    command = lancer.bridge_command("fusion", script)
    assert command.startswith("cmd.exe /d /s /c ")
    assert command.endswith('--mode fusion"')
    assert f'"{script}"' in command


def test_ledfx_runs_on_the_given_ports_offline_with_the_extra_arguments(
    lancer: ModuleType,
) -> None:
    args, rest = lancer.build_parser().parse_known_args(
        [
            "--config",
            "C:/cfg",
            "--port",
            "18899",
            "--port-secure",
            "18900",
            "-v",
            "--pause-all",
        ]
    )
    command = lancer.ledfx_command(args, rest)
    assert command[1:3] == ["-m", "ledfx"]
    assert command[command.index("-c") + 1] == "C:/cfg"
    assert command[command.index("-p") + 1] == "18899"
    assert command[command.index("--port_secure") + 1] == "18900"
    assert "--offline" in command
    assert command[-2:] == ["-v", "--pause-all"]
    # Nothing of the launcher's own options is passed on
    assert "--bridge" not in command
    assert args.bridge is None


def test_a_ledfx_already_running_is_not_started_again(lancer: ModuleType) -> None:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        started = lancer.main(
            ["--config", "x", "--port", str(port), "--port-secure", "1", "--no-browser"]
        )
    assert started == 0


@WINDOWS
def test_the_bridge_ends_with_the_job_and_so_does_the_process_it_started(
    lancer: ModuleType, tmp_path: Path
) -> None:
    # A stand-in for the bridge: a script that records what it was given and the id of the
    # Python it runs, which stays alive like the real bridge
    marker, pid_file = tmp_path / "embedded.txt", tmp_path / "pid.txt"
    worker = tmp_path / "worker.py"
    worker.write_text(
        "import os, sys, time\n"
        "open(sys.argv[1], 'w').write(str(os.getpid()))\n"
        "time.sleep(120)\n"
    )
    script = tmp_path / "bridge.bat"
    script.write_text(
        "@echo off\r\n"
        f'(echo %LEDFX_EMBEDDED%) > "{marker}"\r\n'
        f'"{sys.executable}" "{worker}" "{pid_file}"\r\n'
    )
    job = lancer.KillOnCloseJob()
    try:
        process = lancer.start_bridge("unique", job, script)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not pid_file.exists():
            time.sleep(0.1)
        assert marker.read_text().strip() == "1"
        pid = int(pid_file.read_text())
        assert process.poll() is None
        assert (
            str(pid)
            in subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True,
                text=True,
                check=False,
            ).stdout
        )
    finally:
        job.close()
    process.wait(timeout=10)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        listing = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        if str(pid) not in listing:
            break
        time.sleep(0.2)
    assert str(pid) not in listing


def test_netstat_in_the_consoles_own_code_page_does_not_stop_the_launcher(
    lancer: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A French Windows prints "État" in the OEM code page (byte 0x90), which cp1252 refuses
    listing = b"  Proto  Adresse locale   Adresse distante   \x90tat\r\n  UDP    127.0.0.1:6477  *:*  4242\r\n"
    monkeypatch.setattr(
        lancer.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, listing, b""),
    )
    assert lancer.udp_in_use(6477)
    assert not lancer.udp_in_use(6478)


def test_a_netstat_that_cannot_be_run_is_not_taken_for_a_bridge_running(
    lancer: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("netstat")

    monkeypatch.setattr(lancer.subprocess, "run", fail)
    assert not lancer.udp_in_use(6477)
    nothing = subprocess.CompletedProcess([], 0, None, None)
    monkeypatch.setattr(lancer.subprocess, "run", lambda *args, **kwargs: nothing)
    assert not lancer.udp_in_use(6477)


def test_the_real_netstat_of_this_machine_can_be_read(lancer: ModuleType) -> None:
    # Whatever the language and the code page of the console, it returns a yes or a no
    assert lancer.udp_in_use(6477) in (True, False)


def test_ledfx_starts_even_when_the_bridge_cannot(
    lancer: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def broken(*args: object, **kwargs: object) -> bool:
        raise RuntimeError("netstat en panne")

    started: list[list[str]] = []

    class Done:
        def wait(self) -> int:
            return 0

    monkeypatch.setattr(lancer, "udp_in_use", broken)
    monkeypatch.setattr(lancer, "tcp_listening", lambda port: False)
    monkeypatch.setattr(
        lancer.subprocess,
        "Popen",
        lambda command, *args, **kwargs: started.append(command) or Done(),
    )
    code = lancer.main(
        [
            "--config",
            "x",
            "--port",
            "1",
            "--port-secure",
            "2",
            "--bridge",
            "unique",
            "--no-browser",
        ]
    )
    assert code == 0
    assert "ledfx" in started[-1]
    assert "LedFx demarre sans elle" in capsys.readouterr().out


@pytest.mark.parametrize(
    "script",
    sorted([*ROOT.glob("*.bat"), *(ROOT / "icue_bridge").glob("*.bat")]),
    ids=lambda p: p.name,
)
def test_the_batch_files_have_the_line_endings_cmd_needs(script: Path) -> None:
    # cmd.exe misreads a batch file with LF endings: it drops the first character of lines
    content = script.read_bytes()
    assert content.count(b"\n") == content.count(b"\r\n"), script


# The launcher asks for no administrator rights unless told to

LAUNCHER = ROOT / "lancer_ledfx.bat"


def preamble() -> str:
    """The launcher up to the place where the rights have been settled."""
    text = LAUNCHER.read_text(encoding="utf-8")
    return text[: text.index(":after_admin")]


def test_the_launcher_asks_for_administrator_only_when_told_to() -> None:
    text = preamble()
    assert 'set "ADMIN=0"' in text
    # Nothing that asks for the rights can be reached while ADMIN is not 1
    guard = text.index('if not "%ADMIN%"=="1" goto after_admin')
    assert guard < text.index("fltmc")
    assert guard < text.index("-Verb RunAs")
    # Everything that follows the preamble runs with the rights it was given
    assert "RunAs" not in LAUNCHER.read_text(encoding="utf-8").split(":after_admin")[1]


@WINDOWS
def test_the_launcher_goes_straight_on_without_asking_for_administrator(
    tmp_path: Path,
) -> None:
    # Never run it with ADMIN=1: that would raise a real prompt for administrator rights
    assert 'set "ADMIN=0"' in preamble()
    script = tmp_path / "preamble.bat"
    # The batch file's own lines, its :after_admin label, then a line that says it got there
    script.write_bytes(
        (preamble() + ":after_admin\necho REACHED\n").replace("\n", "\r\n").encode()
    )
    result = subprocess.run(
        ["cmd", "/c", str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    assert "REACHED" in result.stdout
    assert "droits administrateur" not in result.stdout.lower()


# The web interface is not opened at each start, unless asked to


def browser_lines() -> str:
    """The lines of the launcher that settle whether the interface opens by itself."""
    text = LAUNCHER.read_text(encoding="utf-8")
    start = text.index('set "OPEN_BROWSER=')
    end = text.index('if "%OPEN_BROWSER%"=="1" set "BROWSER_ARG="')
    return text[start : end + len('if "%OPEN_BROWSER%"=="1" set "BROWSER_ARG="')]


def test_the_launcher_does_not_open_the_interface_unless_told_to() -> None:
    text = LAUNCHER.read_text(encoding="utf-8")
    assert 'set "OPEN_BROWSER=0"' in text
    assert 'set "BROWSER_ARG=--no-browser"' in text
    # What it hands to LedFx's own launcher carries that unless it was turned on
    command = next(
        line for line in text.splitlines() if "lancer.py" in line and "--config" in line
    )
    assert "%BROWSER_ARG%" in command
    # The settings come after the part that asks for rights, with the others
    assert text.index('set "OPEN_BROWSER=0"') > text.index(":after_admin")


@WINDOWS
@pytest.mark.parametrize(("setting", "argument"), [("0", "--no-browser"), ("1", "")])
def test_the_switch_adds_no_browser_when_off_and_nothing_when_on(
    tmp_path: Path, setting: str, argument: str
) -> None:
    script = tmp_path / "browser.bat"
    lines = browser_lines().replace(
        'set "OPEN_BROWSER=0"', f'set "OPEN_BROWSER={setting}"'
    )
    # (a batch file wants CR LF at the end of each line)
    text = (
        "@echo off" + chr(10) + lines + chr(10) + "echo ARG=[%BROWSER_ARG%]" + chr(10)
    )
    script.write_bytes(text.replace(chr(10), chr(13) + chr(10)).encode())
    result = subprocess.run(
        ["cmd", "/c", str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    assert f"ARG=[{argument}]" in result.stdout


def test_the_launcher_script_in_python_opens_nothing_when_told_not_to() -> None:
    source = (ROOT / "tools" / "lancer.py").read_text(encoding="utf-8")
    # Both places that open the interface are behind the same switch
    assert source.count("--no-browser") >= 1
    assert "if not rest and not args.no_browser:" in source
    assert "if not args.no_browser:" in source
