from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Callable, Mapping


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CIRCUIT = PROJECT_ROOT / "processor" / "processor.dig"
DEFAULT_OUTPUT = CIRCUIT.parent / "out.bin"
DEFAULT_PROGRAM = PROJECT_ROOT / "programs" / "Ball.masm"


def shown(path: Path) -> str:
    """The path relative to the current directory, or the absolute path when it lies outside of it."""
    try:
        relative = os.path.relpath(path)
    except ValueError:
        return str(path)
    return str(path) if relative.startswith(os.pardir) else relative


JAR_ENVIRONMENT_VARIABLE = "DIGITAL_JAR"
JAVA_EXECUTABLE = "java"


class DigitalNotFoundError(Exception):
    pass


def find_digital_jar(jar: str | Path | None = None, environment: Mapping[str, str] = os.environ) -> Path:
    chosen = jar or environment.get(JAR_ENVIRONMENT_VARIABLE)
    if not chosen:
        raise DigitalNotFoundError(
            f"Path to Digital.jar not given. Give it after -r or set {JAR_ENVIRONMENT_VARIABLE}.")
    path = Path(chosen)
    if not path.is_file():
        raise DigitalNotFoundError(f"Digital.jar not found at {shown(path)}")
    return path


def build_command(jar: Path, circuit: Path) -> list[str]:
    return [JAVA_EXECUTABLE, "-jar", str(jar), str(circuit)]


def launch(jar: Path, circuit: Path) -> subprocess.Popen:
    try:
        return subprocess.Popen(build_command(jar, circuit))
    except OSError as error:
        raise DigitalNotFoundError(f"Could not start Java: {error.strerror}") from error


class DigitalSession:
    """Keeps at most one Digital window open for the circuit."""

    def __init__(
        self,
        jar: Path,
        circuit: Path,
        start: Callable[[Path, Path], subprocess.Popen] = launch,
    ):
        self._jar = jar
        self._circuit = circuit
        self._start = start
        self._process: subprocess.Popen | None = None

    def ensure_running(self) -> bool:
        """Starts Digital unless its window is still open. Returns True when it was started."""
        if self._process is not None and self._process.poll() is None:
            return False
        self._process = self._start(self._jar, self._circuit)
        return True


DEFAULT_INTERVAL_SECONDS = 0.5


def watch(
    path: str | Path,
    on_change: Callable[[], None],
    should_stop: Callable[[], bool] = lambda: False,
    interval: float = DEFAULT_INTERVAL_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Calls on_change every time the file's modification time changes, until should_stop returns true."""
    target = Path(path)
    last_seen = _modified(target)
    while not should_stop():
        sleep(interval)
        current = _modified(target)
        if current != last_seen:
            last_seen = current
            on_change()


def _modified(path: Path) -> int | None:
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None
