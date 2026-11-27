from contextlib import ExitStack
from functools import partial
from pathlib import Path
import queue
import socket
import tempfile
import time
import unittest

from src.chat import ChatService
from src.cli import Console, main
from src.discovery import LocalDiscovery
from src.file_transfer import FileTransferManager
from src.application import Application


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.apps = []
        with ExitStack() as stack:
            udp = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            udp.bind(("127.0.0.1", 0))
            udp_port = udp.getsockname()[1]
            reservations = [stack.enter_context(socket.socket()) for _ in range(3)]
            for s in reservations:
                s.bind(("127.0.0.1", 0))
            ports = [s.getsockname()[1] for s in reservations]
            udp.close()
            for index, (name, port) in enumerate(zip(("Alice", "Bob", "Bob"), ports)):
                reservations[index].close()
                local = {"peer_id": f"127.0.0.1:{port}", "name": name, "ip": "127.0.0.1",
                         "tcp_port": port, "status": "online"}
                app = Application(local, ChatService,
                                  partial(FileTransferManager, downloads_dir=self.root / str(index)),
                                  discovery_factory=partial(LocalDiscovery, udp_port=udp_port))
                self.addCleanup(app.shutdown)
                self.apps.append(app)
                app.start()
            for app in self.apps:
                app.discovery.set_status("online")
        self.wait_until(lambda: all(len(a.discovery.get_peers()) == 2 for a in self.apps))
        self.output = []
        self.console = Console(self.apps[0], output=self.output.append)

    def wait_until(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate():
            if time.monotonic() > deadline:
                self.fail("Socket operation timed out")
            time.sleep(0.01)

    def drain(self):
        while True:
            try:
                self.console.process_event(self.apps[0].events.get_nowait())
            except queue.Empty:
                return

    def test_commands_duplicate_names_unread_and_leave(self):
        console = self.console
        console.handle_line("/chat Bob")
        self.assertIn("Tên bị trùng", self.output[-1])
        for line in ("hello", "/send missing", "/chat", "/status busy", "/chat 999", "/unknown"):
            console.handle_line(line)
            self.assertTrue(self.output[-1].startswith("[!]"), self.output)
        console.handle_line("/list")
        console.handle_line("/chat 1")
        pid = console.active
        self.assertIn(pid, self.apps[0].discovery.get_peers())
        other = next(a for a in self.apps[1:] if a.local_peer["peer_id"] != pid)
        other.chat.send_message(self.apps[0].local_peer["peer_id"], "unread 0")
        other.chat.send_message(self.apps[0].local_peer["peer_id"], "unread 1")
        oid = other.local_peer["peer_id"]
        self.wait_until(lambda: self.apps[0].chat.get_conversation(oid)["unread"] == 2)
        self.drain()
        self.assertIn("(2 unread)", "\n".join(self.output))
        switch_mark = len(self.output)
        console.handle_line(f"/chat {oid}")
        joined = "\n".join(self.output[switch_mark:])
        self.assertLess(joined.index("[*] Switched to Bob — 2 unread:"), joined.index("[Bob] unread 0"))
        self.assertLess(joined.index("[Bob] unread 0"), joined.index("[Bob] unread 1"))
        self.assertEqual(self.apps[0].chat.get_conversation(oid)["unread"], 0)
        console.handle_line("/leave")
        self.assertIsNone(console.active)
        self.assertTrue(self.apps[0].chat._listener)
        self.assertFalse(console.handle_line("/quit"))

    def test_quoted_windows_path_preserved_and_missing_file_reports_error(self):
        from unittest.mock import patch
        console = self.console
        console.handle_line("/chat 1")
        path = r'C:\My Documents\Báo cáo.txt'
        with patch.object(self.apps[0].files, "send_file") as send:
            console.handle_line(f'/send "{path}"')
            self.assertEqual(send.call_args.args[1], Path(path))
        console.handle_line('/send "unterminated')
        self.assertIn("thiếu dấu", self.output[-1])
        console.handle_line("/send no-such-source.bin")
        self.wait_until(lambda: not self.apps[0].files.active_transfer_ids)
        self.drain()
        self.assertTrue(any("no-such-source.bin" in line and line.startswith("[!]") for line in self.output))

    def test_no_duplicate_online_notices_or_message_replay(self):
        self.drain()
        before = sum("is now online" in line for line in self.output)
        for app in self.apps:
            app.discovery.set_status("online")
        self.wait_until(lambda: self.apps[0].events.qsize() >= 2)
        self.drain()
        self.assertEqual(sum("is now online" in line for line in self.output), before)
        self.console.handle_line("/chat 1")
        self.console.handle_line("Chào bạn 🙂")
        pid = self.console.active
        self.wait_until(lambda: self.apps[0].chat.get_conversation(pid)["messages"][-1]["state"] == "sent")
        self.drain()
        self.assertEqual(sum("[Alice] Chào bạn 🙂" in line for line in self.output), 1)
        self.console.handle_line("/chat 1")
        self.drain()
        self.assertEqual(sum("[Alice] Chào bạn 🙂" in line for line in self.output), 1)

    def test_invalid_cli_arguments(self):
        from unittest.mock import patch
        with patch("sys.stderr"), patch("src.cli.Application") as factory:
            for args in (("--port", "0"), ("--udp-port", "0"), ("--file-rate", "-1"),
                         ("--ip", "192.168.1.2"), ("--broadcast", "0.0.0.0")):
                with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                    main(["--name", "Alice", "--local", *args])
                self.assertEqual(error.exception.code, 2)
            factory.assert_not_called()

    def test_outgoing_message_resumes_online_but_incoming_and_commands_do_not(self):
        alice, bob, observer = self.apps
        aid, bid = alice.local_peer["peer_id"], bob.local_peer["peer_id"]
        self.console.handle_line("/status away")
        self.wait_until(lambda: all(app.discovery.get_peers()[aid]["status"] == "away"
                                   for app in (bob, observer)))
        self.console.handle_line("no partner selected")
        self.console.handle_line(f"/chat {bid}")
        self.console.handle_line("/list")
        self.console.handle_line("/unknown")
        self.console.handle_line("   ")
        self.console.handle_line("x" * (64 * 1024 + 1))
        bob.chat.send_message(aid, "incoming while away")
        self.wait_until(lambda: any(m["text"] == "incoming while away"
                                   for m in alice.chat.get_conversation(bid)["messages"]))
        self.assertEqual(alice.discovery.local_peer["status"], "away")
        self.assertTrue(all(app.discovery.get_peers()[aid]["status"] == "away"
                            for app in (bob, observer)))

        self.console.handle_line("I am back")
        self.wait_until(lambda: any(m["text"] == "I am back" and not m["outgoing"]
                                   for m in bob.chat.get_conversation(aid)["messages"]))
        self.wait_until(lambda: all(app.discovery.get_peers()[aid]["status"] == "online"
                                   for app in (bob, observer)))
        self.assertEqual(alice.discovery.local_peer["status"], "online")

    def test_failed_presence_update_keeps_tcp_chat_working_and_does_not_claim_online(self):
        from unittest.mock import patch

        alice, bob = self.apps[:2]
        aid, bid = alice.local_peer["peer_id"], bob.local_peer["peer_id"]
        self.console.handle_line(f"/chat {bid}")
        self.console.handle_line("establish chat")
        self.wait_until(lambda: any(m["text"] == "establish chat"
                                   for m in bob.chat.get_conversation(aid)["messages"]))
        self.console.handle_line("/status away")
        self.wait_until(lambda: bob.discovery.get_peers()[aid]["status"] == "away")
        with patch.object(alice.discovery, "set_status", side_effect=OSError("UDP unavailable")) as update:
            self.console.handle_line("chat survives UDP failure")
            self.wait_until(lambda: any(m["text"] == "chat survives UDP failure"
                                       for m in bob.chat.get_conversation(aid)["messages"]))
            update.assert_called_once_with("online")
        self.assertEqual(alice.discovery.local_peer["status"], "away")
        self.assertEqual(bob.discovery.get_peers()[aid]["status"], "away")
        self.assertTrue(any("UDP unavailable" in line and "online" in line for line in self.output))

        self.console.handle_line("try activity again")
        self.wait_until(lambda: bob.discovery.get_peers()[aid]["status"] == "online")

    def test_interactive_input_keeps_draft_and_cursor_and_ctrl_c_shuts_down(self):
        import io
        import threading
        from unittest.mock import patch
        from prompt_toolkit import PromptSession
        from prompt_toolkit.application import create_app_session
        from prompt_toolkit.input import create_pipe_input
        from prompt_toolkit.output import DummyOutput

        output = io.StringIO()

        class CapturedOutput(DummyOutput):
            def write(self, data):
                output.write(data)

            write_raw = write

        failures = []
        console = Console(self.apps[0])
        bid = self.apps[1].local_peer["peer_id"]
        with create_pipe_input() as pipe:
            session = PromptSession(input=pipe, output=DummyOutput())

            def interact():
                try:
                    self.wait_until(lambda: session.app.is_running)
                    pipe.send_text(f"/chat {bid}\n")
                    self.wait_until(lambda: console.active == bid and session.app.is_running)
                    pipe.send_text("Tôi đang viết tin nhắn")
                    self.wait_until(lambda: session.default_buffer.text == "Tôi đang viết tin nhắn")
                    pipe.send_text("\x1b[D\x1b[D")
                    self.wait_until(lambda: session.default_buffer.cursor_position == len("Tôi đang viết tin nhắn") - 2)
                    cursor = session.default_buffer.cursor_position
                    self.apps[1].chat.send_message(self.apps[0].local_peer["peer_id"], "Tin đến khi đang gõ")
                    self.wait_until(lambda: "[Bob] Tin đến khi đang gõ" in output.getvalue())
                    self.assertEqual(session.default_buffer.text, "Tôi đang viết tin nhắn")
                    self.assertEqual(session.default_buffer.cursor_position, cursor)
                    pipe.send_text("!")
                    expected = "Tôi đang viết tin nhắn"[:cursor] + "!" + "Tôi đang viết tin nhắn"[cursor:]
                    self.wait_until(lambda: session.default_buffer.text == expected)
                    pipe.send_text("\n")
                    self.wait_until(lambda: any(
                        m["text"] == expected and not m["outgoing"]
                        for m in self.apps[1].chat.get_conversation(self.apps[0].local_peer["peer_id"])["messages"]))
                except BaseException as error:
                    failures.append(error)
                finally:
                    pipe.send_text("\x03")

            worker = threading.Thread(target=interact, name="test-interactive-input")
            with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout", output), \
                    patch.object(output, "isatty", return_value=True), \
                    patch("prompt_toolkit.PromptSession", return_value=session), \
                    create_app_session(input=pipe, output=CapturedOutput()):
                worker.start()
                console.run()
                worker.join(8)
            self.assertFalse(worker.is_alive())
        if failures:
            raise failures[0]
        self.assertIsNone(self.apps[0].chat._listener)
        self.assertFalse(console._worker.is_alive())
        self.assertIn("Đã đóng ứng dụng", output.getvalue())


if __name__ == "__main__":
    unittest.main()
