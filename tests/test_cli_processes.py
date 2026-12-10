"""Acceptance over real UDP/TCP and three independent Python processes.

No peer injection and no shortened heartbeat/timeout. stdin pipes exercise the
same commands as CMD; visual console redraw still needs a physical CMD check.
"""

from contextlib import ExitStack
from datetime import datetime
import hashlib
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PeerProcess:
    def __init__(self, name, port, udp, destination):
        self.lines = []
        self.condition = threading.Condition()
        self.process = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-u", "lanchat.py", "--name", name,
             "--port", str(port), "--udp-port", str(udp), "--local", "--debug",
             "--downloads", str(destination), "--file-rate", "262144"],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", bufsize=1,
        )
        self.reader = threading.Thread(target=self._read, name=f"test-output-{name}")
        self.reader.start()

    def _read(self):
        for line in self.process.stdout:
            with self.condition:
                self.lines.append(line.rstrip())
                self.condition.notify_all()

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def wait(self, text, start=0, timeout=8):
        deadline = time.monotonic() + timeout
        with self.condition:
            while True:
                for i in range(start, len(self.lines)):
                    if text in self.lines[i]:
                        return i, self.lines[i]
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise AssertionError(f"Missing {text!r}; output:\n" + "\n".join(self.lines[-35:]))
                self.condition.wait(remaining)

    def close(self):
        if self.process.poll() is None:
            try:
                self.send("/quit")
                self.process.wait(8)
            except (OSError, subprocess.TimeoutExpired):
                self.process.kill()
                self.process.wait(5)
        self.reader.join(3)
        self.process.stdin.close()
        self.process.stdout.close()


class IndependentProcessTests(unittest.TestCase):
    def test_occupied_tcp_port_exits_cleanly_without_advertising(self):
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "lanchat.py", "--name", "Blocked", "--local",
                 "--port", str(occupied.getsockname()[1]), "--debug"],
                cwd=ROOT, input="/quit\n", text=True, encoding="utf-8", capture_output=True, timeout=8)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Không chạy được LAN Chat", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("UDP SEND", result.stdout)

    def test_debug_is_off_by_default_and_eof_stops_process(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        # Both entry points must work even when Tkinter cannot be imported.
        headless = """
import importlib.abc
import runpy
import sys
class NoTk(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'tkinter' or fullname.startswith('tkinter.'):
            raise ImportError('Tkinter is unavailable in the CMD-only test')
sys.meta_path.insert(0, NoTk())
runpy.run_module(sys.argv.pop(1), run_name='__main__')
"""
        for entry in ("lanchat", "src.main"):
            with self.subTest(entry=entry):
                result = subprocess.run(
                    [sys.executable, "-X", "utf8", "-c", headless, entry, "--name", "Normal",
                     "--local", "--port", str(port)],
                    cwd=ROOT, input="/help\n/status away\n/list\n", text=True, encoding="utf-8",
                    capture_output=True, timeout=8)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("UDP SEND", result.stdout)
                self.assertNotIn("UDP RECV", result.stdout)
                self.assertIn("Đã đóng ứng dụng", result.stdout)

    def test_three_peers_discovery_timing_chat_files_errors_and_shutdown(self):
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            root = Path(temporary)
            reservations = [stack.enter_context(socket.socket()) for _ in range(3)]
            for reservation in reservations:
                reservation.bind(("127.0.0.1", 0))
            ports = [s.getsockname()[1] for s in reservations]
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.bind(("127.0.0.1", 0))
                udp_port = udp.getsockname()[1]
            peers = []
            for name, port, reservation in zip(("Alice", "Bob", "Charlie"), ports, reservations):
                reservation.close()
                peer = PeerProcess(name, port, udp_port, root / name)
                stack.callback(peer.close)
                peers.append(peer)
            alice, bob, charlie = peers
            for peer, names in ((alice, ("Bob", "Charlie")), (bob, ("Alice", "Charlie")),
                                (charlie, ("Alice", "Bob"))):
                for name in names:
                    peer.wait(f"{name} is now online")
                self.assertIsNone(peer.process.poll())
            mark = len(alice.lines)
            alice.send("/list")
            alice.wait(f"Bob | 127.0.0.1:{ports[1]} | online | Unread: 0", mark)
            alice.wait(f"Charlie | 127.0.0.1:{ports[2]} | online | Unread: 0", mark)
            bob.send("/status away")
            alice.wait("[*] Bob: away")
            alice.send("/chat Bob")
            bob.send("/list")
            bob.wait("1. Alice")
            bob.send("/chat 1")
            alice.wait("Connected to Bob")
            bob.wait("Connected to Alice")
            for text in ("Xin chào Bob 🙂", "message 1", "message 2"):
                alice.send(text)
            positions = [bob.wait(f"[Alice] {text}")[0] for text in
                         ("Xin chào Bob 🙂", "message 1", "message 2")]
            self.assertEqual(positions, sorted(positions))
            mark = len(alice.lines)
            alice.send("/list")
            alice.wait(f"Bob | 127.0.0.1:{ports[1]} | away | Unread: 0", mark)
            bob.send("Chào Alice, nhận đủ rồi!")
            alice.wait("[Bob] Chào Alice, nhận đủ rồi!")
            alice.wait("[*] Bob: online", mark)
            mark = len(alice.lines)
            alice.send("/list")
            alice.wait(f"Bob | 127.0.0.1:{ports[1]} | online | Unread: 0", mark)
            charlie.send("/chat Alice")
            charlie.send("unread first")
            charlie.send("unread second")
            alice.wait("New message from Charlie (2 unread)")
            switch_mark = len(alice.lines)
            alice.send("/chat Charlie")
            switched = alice.wait("[*] Switched to Charlie — 2 unread:", switch_mark)[0]
            first = alice.wait("[Charlie] unread first", switch_mark)[0]
            second = alice.wait("[Charlie] unread second", switch_mark)[0]
            self.assertLess(switched, first)
            self.assertLess(first, second)
            mark = len(alice.lines)
            alice.send("/list")
            alice.wait(f"Charlie | 127.0.0.1:{ports[2]} | online | Unread: 0", mark)
            alice.send("/chat Bob")

            sources = {"sample report.txt": "Tiếng Việt có dấu 🙂".encode(), "empty.bin": b"",
                       "large binary.bin": bytes(range(256)) * 8192}
            for name, data in sources.items():
                source = root / name
                source.write_bytes(data)
                mark_a, mark_b = len(alice.lines), len(bob.lines)
                alice.send(f'/send "{source}"')
                bob.wait(f"receive {name}", mark_b)
                if name == "large binary.bin":
                    alice.send("chat while sending")
                    bob.send("reply while receiving")
                    bob.wait("[Alice] chat while sending", mark_b)
                    alice.wait("[Bob] reply while receiving", mark_a)
                    self.assertFalse(any(f"send {name}" in line and "completed" in line
                                         for line in alice.lines[mark_a:]))
                alice.wait("File transfer completed.", mark_a, timeout=15)
                bob.wait("File transfer completed.", mark_b, timeout=15)
                received = root / "Bob" / name
                self.assertEqual(hashlib.sha256(received.read_bytes()).digest(), hashlib.sha256(data).digest())
                if name == "large binary.bin":
                    sends = [line for line in alice.lines[mark_a:] if "UDP SEND" in line]
                    self.assertGreaterEqual(len(sends), 2, sends)
                    self.assertTrue(any(re.search(r": [1-9][0-9]?%", line) for line in alice.lines[mark_a:]))
            mark = len(alice.lines)
            alice.send(f'/send "{root / "sample report.txt"}"')
            alice.wait("File transfer completed.", mark)
            self.assertEqual((root / "Bob" / "sample report (1).txt").read_bytes(), sources["sample report.txt"])
            self.assertFalse(list((root / "Bob").glob(".lan-*.part")))

            mark = len(alice.lines)
            alice.send("/send no-such-source.bin")
            alice.wait("[!] send no-such-source.bin", mark)
            alice.send("/unknown")
            alice.wait("Lệnh không hợp lệ", mark)
            alice.send("/leave")
            alice.wait("Đã rời cuộc trò chuyện.", mark)
            alice.send("no target")
            alice.wait("Chưa chọn người chat", mark)
            alice.send("/chat Bob")
            alice.send("reconnect works")
            bob.wait("[Alice] reconnect works")

            # The killed peer sends no graceful offline datagram. Wait for the
            # real ten-second last_seen timeout while survivors keep heartbeat.
            mark = len(alice.lines)
            charlie.process.kill()
            charlie.process.wait(5)
            _, timeout_line = alice.wait(f"TIMEOUT 127.0.0.1:{ports[2]}", mark, timeout=13)
            elapsed = float(re.search(r"elapsed=([0-9.]+)s", timeout_line).group(1))
            self.assertGreaterEqual(elapsed, 10)
            self.assertLess(elapsed, 11.5)
            alice.wait("Charlie is now offline", mark)
            alice.send("/chat Charlie")
            alice.wait("Không tìm thấy peer", mark)
            times = []
            for line in alice.lines:
                if "UDP SEND" in line:
                    stamp = re.search(r"\[(\d{4}-\d\d-\d\dT[^]]+)\]", line)
                    times.append(datetime.fromisoformat(stamp.group(1)))
            intervals = [(b-a).total_seconds() for a, b in zip(times, times[1:])]
            self.assertGreaterEqual(len(intervals), 3)
            self.assertTrue(all(2.8 <= interval <= 3.5 for interval in intervals), intervals)
            print(f"\nReal sockets: UDP intervals={intervals}; offline={elapsed:.3f}s; "
                  "three independent processes; chat+file overlap; SHA-256 verified.")
            for peer in (alice, bob):
                peer.send("/quit")
                self.assertEqual(peer.process.wait(8), 0, "\n".join(peer.lines[-20:]))
                peer.reader.join(2)
                self.assertFalse(peer.reader.is_alive())


if __name__ == "__main__":
    unittest.main()
