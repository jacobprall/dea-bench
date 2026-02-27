"""Tmux session wrapper for interacting with containers."""

import time
import subprocess

from dea_bench.utils.logger import logger


class TmuxSession:
    def __init__(self, session_name: str, container_name: str):
        self._session_name = session_name
        self._container_name = container_name
        self._logger = logger.getChild(__name__)

    @property
    def session_name(self) -> str:
        return self._session_name

    def send_keys(
        self,
        keys: list[str],
        block: bool = False,
        max_timeout_sec: float = 60.0,
        min_timeout_sec: float = 0.5,
    ) -> None:
        """Send keys to the tmux session.

        If block=True, waits for the command to complete by monitoring
        the pane for a new shell prompt.
        """
        key_str = " ".join(keys)
        cmd = [
            "docker", "exec", self._container_name,
            "tmux", "send-keys", "-t", self._session_name,
        ] + keys

        subprocess.run(cmd, capture_output=True, text=True, check=True)

        if block:
            self._wait_for_prompt(max_timeout_sec, min_timeout_sec)

    def _wait_for_prompt(self, timeout: float, poll_interval: float = 0.5) -> None:
        """Wait for the shell prompt to reappear, indicating command completion."""
        start = time.time()
        last_content = ""

        while time.time() - start < timeout:
            time.sleep(poll_interval)
            content = self.capture_pane()

            # If content hasn't changed for two polls, assume done
            if content == last_content and content.strip():
                lines = content.strip().split("\n")
                last_line = lines[-1].strip() if lines else ""
                if last_line.endswith("$") or last_line.endswith("#") or last_line.endswith("%"):
                    return
            last_content = content

        raise TimeoutError(
            f"Command did not complete within {timeout}s in session {self._session_name}"
        )

    def capture_pane(self, capture_entire: bool = False) -> str:
        """Capture the current tmux pane content."""
        cmd = [
            "docker", "exec", self._container_name,
            "tmux", "capture-pane", "-t", self._session_name, "-p",
        ]
        if capture_entire:
            cmd.extend(["-S", "-"])

        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.stdout

    def kill_session(self) -> None:
        cmd = [
            "docker", "exec", self._container_name,
            "tmux", "kill-session", "-t", self._session_name,
        ]
        subprocess.run(cmd, capture_output=True, text=True)
