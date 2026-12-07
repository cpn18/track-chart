"""Unit tests for the simulator timestamp seek contract."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import simulator
import util

TIMES: tuple[str, ...] = (
    "2026-11-16T18:00:00.000Z",
    "2026-11-16T18:00:01.000Z",
    "2026-11-16T18:00:02.000Z",
)


class FakeRequest:
    """Minimal request object used by simulator handlers.

    The simulator handlers receive an HTTP request object. This test double
    provides only the request and response members used by those handlers.
    """

    def __init__(self, body: bytes = b"") -> None:
        self.rfile: io.BytesIO = io.BytesIO(body)
        self.headers: dict[str, str] = {"content-length": str(len(body))}
        self.responses: list[int] = []
        self.errors: list[tuple[int, str]] = []
        self.wfile: io.BytesIO = io.BytesIO()

    def send_response(self, status: int) -> None:
        """Record an HTTP response status."""
        self.responses.append(status)

    def send_header(self, _name: str, _value: str) -> None:
        """Accept a response header without serializing it."""

    def end_headers(self) -> None:
        """Mark the end of the response headers."""

    def send_error(self, status: int, message: str) -> None:
        """Record an HTTP error response."""
        self.errors.append((status, message))


def write_packets(path: Path) -> None:
    """Write a small, ordered JSONL playback file for the tests."""
    with path.open("w", encoding="utf-8") as data_file:
        for index, timestamp in enumerate(TIMES):
            json.dump({"class": "TPV", "time": timestamp, "index": index}, data_file)
            data_file.write("\n")


class SimulatorSeekTests(unittest.TestCase):
    """Test timestamp bounds, seek requests, and seek playback behavior."""

    def setUp(self) -> None:
        """Save and reset global simulator state before each test."""
        self.original_config = simulator.CONFIG
        self.original_start = simulator.SIM_START
        self.original_generation = simulator.SIM_SEEK_GENERATION
        self.original_done = util.DONE

        # Clear pending playback controls so each test starts independently.
        simulator.SIM_SEEK_EVENT.clear()
        simulator.SIM_RESTART_EVENT.clear()
        simulator.SIM_PLAY_EVENT.set()

    def tearDown(self) -> None:
        """Restore global simulator state after each test."""
        simulator.CONFIG = self.original_config
        simulator.SIM_START = self.original_start
        simulator.SIM_SEEK_GENERATION = self.original_generation
        simulator.SIM_SEEK_EVENT.clear()
        simulator.SIM_RESTART_EVENT.clear()
        simulator.SIM_PLAY_EVENT.set()
        util.DONE = self.original_done

    def test_get_time_bounds_returns_first_and_last_packet_times(self) -> None:
        """The file bounds should match the first and last packet timestamps."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playback.jsonl"
            write_packets(path)

            self.assertEqual(simulator.get_time_bounds(str(path)), (TIMES[0], TIMES[-1]))

    def test_get_config_includes_file_bounds_for_slider(self) -> None:
        """The simulator configuration should expose bounds for the seek slider."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playback.jsonl"
            write_packets(path)
            simulator.CONFIG = {"sim": {"data": str(path), "speedup": 1}}
            request = FakeRequest()

            simulator.handle_get(request, None, None)

            response = json.loads(request.wfile.getvalue())
            self.assertEqual(response["sim"]["first_time"], TIMES[0])
            self.assertEqual(response["sim"]["last_time"], TIMES[-1])

    def test_put_seek_accepts_iso_timestamp_and_signals_playback(self) -> None:
        """A valid ISO timestamp should update the seek request state."""
        simulator.CONFIG = {"sim": {"data": "unused", "speedup": 1}}
        simulator.SIM_START = None
        simulator.SIM_SEEK_GENERATION = 10
        request = FakeRequest(json.dumps({"sim": {"start_time": TIMES[1]}}).encode())

        simulator.handle_put(request, None, None)

        self.assertEqual(request.responses, [200])
        self.assertEqual(simulator.SIM_START, util.parse_time(TIMES[1]))
        self.assertEqual(simulator.SIM_SEEK_GENERATION, 11)
        self.assertTrue(simulator.SIM_SEEK_EVENT.is_set())

    def test_put_seek_rejects_invalid_timestamp_without_changing_state(self) -> None:
        """An invalid timestamp should return HTTP 400 without changing state."""
        simulator.CONFIG = {"sim": {"data": "unused", "speedup": 1}}
        simulator.SIM_START = util.parse_time(TIMES[0])
        simulator.SIM_SEEK_GENERATION = 4
        request = FakeRequest(json.dumps({"sim": {"start_time": "not-a-time"}}).encode())

        simulator.handle_put(request, None, None)

        self.assertEqual(request.errors[0][0], 400)
        self.assertEqual(simulator.SIM_START, util.parse_time(TIMES[0]))
        self.assertEqual(simulator.SIM_SEEK_GENERATION, 4)

    def test_playback_resumes_at_first_packet_on_or_after_seek_time(self) -> None:
        """Playback should skip packets before the requested timestamp."""
        with tempfile.TemporaryDirectory() as directory:
            data_path = Path(directory) / "playback.jsonl"
            write_packets(data_path)
            simulator.CONFIG = {
                "class": "CONFIG",
                "time": TIMES[0],
                "sim": {"data": str(data_path), "speedup": 1_000_000, "logging": False},
                "analyzer": {"udp": {"host": "127.0.0.1", "port": 1}},
            }
            simulator.SIM_START = util.parse_time(TIMES[1])
            simulator.SIM_SEEK_GENERATION = 20
            simulator.SIM_SEEK_EVENT.set()
            util.DONE = False
            sent_packets: list[dict[str, object]] = []

            with patch.object(
                simulator,
                "send_udp",
                side_effect=lambda _sock, _ip, _port, packet: sent_packets.append(packet),
            ):
                playback = simulator.Simulator(Path(directory) / "output")
                playback.initialize_sim()
                try:
                    playback.simulate_cycle()
                finally:
                    playback.udp_socket.close()

            self.assertEqual([packet["time"] for packet in sent_packets], list(TIMES[1:]))


if __name__ == "__main__":
    unittest.main()
