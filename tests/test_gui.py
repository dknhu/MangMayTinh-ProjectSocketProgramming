"""Real Tk widgets and production TCP/UDP services, not an in-memory relay."""
import hashlib
import io
from pathlib import Path
import socket
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from src.cli import Console
from src.gui import Messenger
from src.gui_model import Draft, Preferences, Settings, State


def port(kind=socket.SOCK_STREAM):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ModelTests(unittest.TestCase):
    def test_revision_and_draft_acceptance(self):
        state = State()
        event = dict(peer_id="a", revision=3, unread=2, messages=[dict(id=8, text="Chào")])
        self.assertTrue(state.conversation(event))
        self.assertFalse(state.conversation({**event, "revision": 2, "unread": 0}))
        self.assertFalse(state.conversation(event))
        self.assertEqual(state.conversations["a"]["unread"], 2)
        state.drafts["a"] = Draft("Tiếng Việt", generation=2)
        self.assertFalse(state.accepted("a", 1, "Tiếng Việt"))
        self.assertTrue(state.accepted("a", 2, "Tiếng Việt"))
        self.assertEqual(state.draft("a").text, "")

    def test_preferences_only_ui_and_corrupt_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            pref = Preferences(Path(folder) / "ui.json")
            pref.write("dark", True)
            self.assertEqual(pref.read(), ("dark", True))
            self.assertEqual(set(__import__("json").loads(pref.path.read_text())), {"theme", "reduced_motion"})
            pref.path.write_text("broken")
            self.assertEqual(pref.read(), ("light", False))

    def test_configuration_rejects_before_start(self):
        for values in (dict(name=" "), dict(name="a", mode="Local", ip="192.168.1.2"),
                       dict(name="a", mode="Local", port="0"), dict(name="a", mode="Local", rate="-1"),
                       dict(name="a", mode="Local", udp="65536")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                Settings(**values).create()


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Real Tk display unavailable: {exc}")
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(args)
        self.ui = Messenger(self.root, Preferences(self.folder / "ui.json"))
        self.windows = [self.ui]
        self.apps = []
        self.udp = port(socket.SOCK_DGRAM)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for app in self.apps:
            app.shutdown()
        for ui in reversed(self.windows):
            if ui.app:
                ui.app.shutdown()
            if not ui.finished:
                ui.finish()
            ui.commands.thread.join(3)
        self.assertFalse(self.errors, self.errors)

    def pump(self, condition=lambda: False, timeout=.2):
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            self.root.update()
            if condition():
                return True
            time.sleep(.01)
        return condition()

    def wait(self, condition, timeout=6):
        self.assertTrue(self.pump(condition, timeout), "Timed out waiting for production UI/network state")

    def start_ui(self, ui=None, name="Thiên Trí", tcp=None):
        ui = ui or self.ui
        for key, value in dict(name=name, mode="Local", port=str(tcp or port()), udp=str(self.udp),
                               downloads=str(self.folder / name), rate="262144").items():
            ui.fields[key].set(value)
        ui.start()
        self.wait(lambda: ui.app is not None and hasattr(ui, "composer"))
        return ui

    def peer(self, name="Khánh Như"):
        app = Settings(name, mode="Local", port=str(port()), udp=str(self.udp), downloads=str(self.folder/name), rate="262144").create()
        app.start()
        self.apps.append(app)
        pid = app.local_peer["peer_id"]
        self.wait(lambda: pid in self.ui.state.peers and self.ui.app.local_peer["peer_id"] in app.discovery.get_peers())
        return app

    def select(self, pid):
        self.ui.select(pid)
        self.wait(lambda: self.ui.app.chat.get_conversation(pid)["revision"] > 0)
        self.pump()

    def contents(self):
        return (self.ui.composer.get("1.0", "end-1c"), self.ui.composer.index("insert"),
                tuple(map(str, self.ui.composer.tag_ranges("sel"))), self.root.focus_get())

    def test_startup_failure_cleanup_retry_and_shutdown(self):
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            reserved.listen()
            for key, value in dict(name="Trí", mode="Local", port=str(reserved.getsockname()[1]), udp=str(self.udp)).items():
                self.ui.fields[key].set(value)
            self.ui.start()
            self.wait(lambda: not self.ui.starting)
            self.assertIsNone(self.ui.app)
            self.assertTrue(self.ui.error.get())
            self.assertFalse(hasattr(self.ui, "composer"))
        self.start_ui()
        self.ui.close()
        self.wait(lambda: self.ui.finished)
        self.ui.commands.thread.join(2)
        self.assertFalse(self.ui.commands.thread.is_alive())

    def test_minimum_size_composer_and_confirmation_rendering(self):
        self.start_ui()
        self.root.geometry("860x620")
        self.pump()
        self.assertTrue(self.ui.send_button.winfo_ismapped())
        self.assertLessEqual(self.ui.send_button.winfo_rootx()+self.ui.send_button.winfo_width(),
                             self.root.winfo_rootx()+self.root.winfo_width())
        event = dict(type="transfer_progress", transfer_id="example", peer_id="127.0.0.1:5001",
                     filename="binary.bin", direction="send", total_bytes=10, bytes_done=10,
                     percent=100, stage="awaiting_confirmation")
        self.ui.process_event(event)
        self.assertIn("Chờ FILE_OK", self.ui.transfer_view.item("example", "values")[1])
        self.ui.process_event({**event, "type": "transfer_completed"})
        self.assertIn("Hoàn tất", self.ui.transfer_view.item("example", "values")[1])
        self.ui.process_event({**event, "type": "transfer_failed", "error": "Connection lost"})
        self.assertIn("Connection lost", self.ui.error.get())

    def test_draft_focus_selection_theme_events_and_switching(self):
        self.start_ui()
        a = self.peer()
        b = self.peer("Hoàng Minh")
        aid, bid = a.local_peer["peer_id"], b.local_peer["peer_id"]
        self.select(aid)
        composer = self.ui.composer
        composer.insert("1.0", "Tiếng Việt: tôi đang viết…\ndòng thứ hai")
        composer.mark_set("insert", "1.8")
        composer.tag_add("sel", "1.2", "1.6")
        composer.focus_force()
        self.pump()
        before = self.contents()
        a.chat.send_message(self.ui.app.local_peer["peer_id"], "Tin đến khi bạn đang nhập")
        self.wait(lambda: len(self.ui.state.conversations[aid]["messages"]) == 1)
        self.assertEqual(self.contents(), before)
        for theme in ("dark", "light"):
            self.ui.toggle_theme()
            self.pump()
            self.assertEqual(self.ui.theme, theme)
            self.assertEqual(self.contents(), before)
        self.ui.select(bid)
        composer.insert("1.0", "Bản nháp B")
        self.pump()
        self.ui.select(aid)
        self.assertIs(self.ui.composer, composer)
        self.assertEqual(self.contents(), before)
        self.assertEqual(self.ui.state.draft(bid).text, "Bản nháp B")
        self.assertIsNone(self.ui.typing.timer)

    def test_polish_layout_keyboard_and_file_events_preserve_editor(self):
        self.start_ui()
        remote = self.peer("W"*64)
        self.select(remote.local_peer["peer_id"])
        ui = self.ui
        self.root.geometry("860x620")
        ui.toggle_transfers()
        self.pump()
        header = ui.title.master.master
        from tkinter import ttk
        for button in header.winfo_children():
            if isinstance(button, ttk.Button):
                self.assertTrue(button.winfo_ismapped())
                self.assertLessEqual(button.winfo_rootx()+button.winfo_width(),
                                     self.root.winfo_rootx()+self.root.winfo_width())
        self.assertGreaterEqual(ui.history.winfo_height(), 80)
        width = sum(ui.transfer_view.column(column, "width") for column in ("file", "state"))
        self.assertLessEqual(width, ui.transfer_view.winfo_width())
        ui.composer.focus_force()
        self.pump()
        ui.composer.event_generate("<Tab>")
        self.root.update()
        self.assertNotEqual(self.root.focus_get(), ui.send_button)
        ui.composer.insert("1.0", "Bản nháp tiếng Việt\nGiữ nguyên khi truyền file")
        ui.composer.mark_set("insert", "1.6")
        ui.composer.tag_add("sel", "1.1", "1.4")
        ui.composer.focus_force()
        self.pump()
        before = self.contents()
        source = self.folder / "polish.bin"
        source.write_bytes(bytes(range(256))*2048)
        remote.files.send_file(remote.resolve_peer(ui.app.local_peer["peer_id"]), source)
        self.wait(lambda: any(e["type"] == "transfer_completed" for e in ui.state.transfers.values()), 10)
        self.assertEqual(self.contents(), before)
        ui.toggle_theme()
        self.pump()
        self.assertEqual(self.contents(), before)
        self.assertFalse(ui.typing.find_all())
        self.assertIsNone(ui.typing.timer)

    def test_theme_text_contrast(self):
        self.pump()
        from src.gui_widgets import THEMES
        def luminance(color):
            channels = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
            channels = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in channels]
            return sum(c*w for c, w in zip(channels, (.2126, .7152, .0722)))
        for name, theme in THEMES.items():
            pairs = [(fg, bg) for fg in ("text", "muted")
                     for bg in ("bg", "surface", "elevated", "incoming", "selected")]
            pairs += [("on_accent", "outgoing")]
            for fg, bg in pairs:
                a, b = sorted((luminance(theme[fg]), luminance(theme[bg])))
                with self.subTest(theme=name, foreground=fg, background=bg):
                    self.assertGreaterEqual((b+.05)/(a+.05), 4.5)

    def test_captured_send_and_validation_failure_preserve_new_draft(self):
        self.start_ui()
        a, b = self.peer(), self.peer("Minh")
        aid, bid = a.local_peer["peer_id"], b.local_peer["peer_id"]
        self.select(aid)
        self.ui.composer.insert("1.0", "Gửi đúng người A")
        self.pump()
        self.ui.send()
        self.ui.select(bid)
        self.ui.composer.insert("1.0", "Giữ nguyên người B")
        self.wait(lambda: not self.ui.pending)
        self.assertEqual(self.ui.composer.get("1.0", "end-1c"), "Giữ nguyên người B")
        local = self.ui.app.local_peer["peer_id"]
        self.wait(lambda: bool(a.chat.get_conversation(local)["messages"]))
        self.assertEqual(a.chat.get_conversation(local)["messages"][-1]["text"], "Gửi đúng người A")
        self.assertEqual(b.chat.get_conversation(local)["messages"], [])
        self.ui.select(aid)
        self.assertEqual(self.ui.composer.get("1.0", "end-1c"), "")
        self.ui.composer.insert("1.0", "á" * 40000)
        self.ui.send()
        self.wait(lambda: not self.ui.pending)
        self.assertEqual(len(self.ui.composer.get("1.0", "end-1c")), 40000)
        self.assertIn("64", self.ui.error.get())

    def test_unread_revisions_scroll_failure_recovery(self):
        self.start_ui()
        a = self.peer()
        aid = a.local_peer["peer_id"]
        local = self.ui.app.local_peer["peer_id"]
        for i in range(25):
            a.chat.send_message(local, f"Nội dung {i}\nDòng hai")
        self.wait(lambda: self.ui.state.conversations.get(aid, {}).get("unread") == 25)
        self.select(aid)
        self.wait(lambda: self.ui.state.conversations[aid]["unread"] == 0)
        self.ui.history.yview_moveto(0)
        anchor = self.ui.history.anchor()
        a.chat.send_message(local, "Tin mới")
        self.wait(lambda: len(self.ui.history.messages) == 26)
        self.assertEqual(self.ui.history.anchor(), anchor)
        self.assertGreater(self.ui.history.new_count, 0)
        event = self.ui.state.conversations[aid]
        self.ui.process_event({**event, "revision": event["revision"]-1, "messages": [], "unread": 100})
        self.assertEqual(len(self.ui.history.messages), 26)
        self.ui.app.chat.leave_chat(aid)
        a.shutdown()
        self.wait(lambda: aid not in self.ui.app.discovery.get_peers(), 13)
        self.ui.composer.insert("1.0", "Khôi phục sau lỗi")
        self.ui.send()
        self.wait(lambda: any(m.get("state") == "failed" for m in self.ui.history.messages))
        self.wait(lambda: not self.ui.pending)
        self.assertEqual(self.ui.composer.get("1.0", "end-1c"), "")
        self.ui.recover("Khôi phục sau lỗi")
        self.assertEqual(self.ui.composer.get("1.0", "end-1c"), "Khôi phục sau lỗi")
        restored = Settings("Khánh Như", mode="Local", port=str(a.local_peer["tcp_port"]),
                            udp=str(self.udp), downloads=str(self.folder/"reconnected")).create()
        restored.start()
        self.apps.append(restored)
        self.wait(lambda: aid in self.ui.app.discovery.get_peers())
        self.ui.send()
        self.wait(lambda: bool(restored.chat.get_conversation(local)["messages"]))
        self.assertEqual(restored.chat.get_conversation(local)["messages"][-1]["text"], "Khôi phục sau lỗi")

    def test_gui_cli_real_files_both_directions_and_chat_overlap(self):
        self.start_ui()
        remote = self.peer()
        output = io.StringIO()
        cli = Console(remote, mode="Local", output=lambda line: output.write(line + "\n"))
        cli.start()
        self.addCleanup(cli.stop)
        rid = remote.local_peer["peer_id"]
        local = self.ui.app.local_peer["peer_id"]
        self.select(rid)
        cli.handle_line(f"/chat {local}")
        body = bytes(range(256))*4096
        source = self.folder / "dữ liệu.bin"
        source.write_bytes(body)
        self.ui.send_file(rid, str(source))
        self.wait(lambda: bool(self.ui.state.transfers))
        self.ui.composer.insert("1.0", "Chat trong lúc gửi file")
        self.ui.send()
        cli.handle_line("Đã nhận tin từ GUI")
        self.wait(lambda: "Chat trong lúc gửi file" in output.getvalue())
        self.wait(lambda: any(m["text"] == "Đã nhận tin từ GUI" for m in self.ui.history.messages))
        self.wait(lambda: any(e["type"] == "transfer_completed" for e in self.ui.state.transfers.values()), 12)
        saved = remote.files.downloads_dir / source.name
        self.assertEqual(hashlib.sha256(saved.read_bytes()).digest(), hashlib.sha256(body).digest())
        cli.handle_line(f'/send "{source}"')
        self.wait(lambda: any(e["type"] == "transfer_completed" and e["direction"] == "receive" for e in self.ui.state.transfers.values()), 12)
        self.assertEqual((self.ui.app.files.downloads_dir/source.name).read_bytes(), body)
        self.assertIn("Hoàn tất", str([self.ui.transfer_view.item(i, "values") for i in self.ui.transfer_view.get_children()]))

    def test_gui_gui_unicode_and_empty_file(self):
        self.start_ui()
        window = tk.Toplevel(self.root)
        other = Messenger(window, Preferences(self.folder / "other.json"))
        self.windows.append(other)
        self.start_ui(other, "Minh")
        aid, bid = self.ui.app.local_peer["peer_id"], other.app.local_peer["peer_id"]
        self.wait(lambda: bid in self.ui.state.peers and aid in other.state.peers)
        self.ui.select(bid)
        other.select(aid)
        self.ui.composer.insert("1.0", "Xin chào từ GUI A")
        self.ui.send()
        other.composer.insert("1.0", "Xin chào từ GUI B")
        other.send()
        self.wait(lambda: len(self.ui.history.messages) == 2 and len(other.history.messages) == 2)
        empty = self.folder / "empty.bin"
        empty.touch()
        self.ui.send_file(bid, str(empty))
        other.send_file(aid, str(empty))
        self.wait(lambda: len(self.ui.state.transfers) == 2 and all(e["type"] == "transfer_completed" for e in self.ui.state.transfers.values()))
        self.assertEqual((self.ui.app.files.downloads_dir/empty.name).read_bytes(), b"")
        self.assertEqual((other.app.files.downloads_dir/empty.name).read_bytes(), b"")
        binary = self.folder / "payload.bin"
        data = bytes(range(256))*2048
        binary.write_bytes(data)
        self.ui.send_file(bid, str(binary))
        other.send_file(aid, str(binary))
        self.wait(lambda: len(self.ui.state.transfers) == 4 and all(e["type"] == "transfer_completed" for e in self.ui.state.transfers.values()), 12)
        for app in (self.ui.app, other.app):
            self.assertEqual(hashlib.sha256((app.files.downloads_dir/binary.name).read_bytes()).digest(), hashlib.sha256(data).digest())

    def test_cancel_transfer_and_shutdown_while_active(self):
        self.start_ui()
        remote = self.peer()
        path = self.folder / "cancel.bin"
        path.write_bytes(bytes(range(256))*8192)
        self.ui.send_file(remote.local_peer["peer_id"], str(path))
        self.wait(lambda: bool(self.ui.state.transfers))
        tid = next(iter(self.ui.state.transfers))
        self.ui.transfer_view.selection_set(tid)
        self.ui.cancel_transfer()
        self.wait(lambda: self.ui.state.transfers[tid]["type"] == "transfer_cancelled")
        self.ui.send_file(remote.local_peer["peer_id"], str(path))
        self.wait(lambda: bool(self.ui.app.files.active_transfer_ids))
        with patch("src.gui.messagebox.askyesno", return_value=False):
            self.ui.close()
        self.assertFalse(self.ui.closing)
        with patch("src.gui.messagebox.askyesno", return_value=True):
            self.ui.close()
        self.wait(lambda: self.ui.finished)
        self.assertEqual(self.ui.app.files.active_transfer_ids, ())


if __name__ == "__main__":
    unittest.main()
