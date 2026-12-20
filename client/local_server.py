import socket
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STOP_TIMEOUT = 1.0  # seconds to wait for a clean exit before killing


class LocalServer:
    """A game server run as a child process, for hosting from the client."""

    def __init__(self, port: int):
        self.port = port
        self.process: subprocess.Popen | None = None

    @property
    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    @property
    def exit_code(self) -> int | None:
        return None if self.process is None else self.process.poll()

    def start(self) -> None:
        """Launch the server. Raises OSError if the port is taken or the process can't be created."""
        if self.alive:
            return
        
        self.check_port_free()
        self.process = subprocess.Popen(
            [sys.executable, "-m", "server.main", "--port", str(self.port)],  # keeps the venv
            cwd=PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True
        )

    def check_port_free(self) -> None:
        """Raise OSError if something is already bound to the server's UDP port."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.bind(("", self.port))
            except OSError as error:
                raise OSError(error.errno, f"port {self.port} is already in use") from error

    def stop(self) -> None:
        """Terminate the server, killing it if it doesn't exit in time."""
        if self.process is None:
            return
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(STOP_TIMEOUT)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None
