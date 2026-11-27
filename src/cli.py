"""Command-line frontend using the existing P2P application and event queue."""

import argparse
from contextlib import nullcontext
from functools import partial
import ipaddress
from pathlib import Path
import queue
import socket
import sys
import threading
import time

from .chat import ChatService
from .discovery import DiscoveryService, LocalDiscovery, validate_ip, validate_name
from .file_transfer import DEFAULT_DOWNLOADS, FileTransferManager
from .application import Application
from .protocol import peer_id

HELP = """/help                  Danh sách lệnh
/list                  Peer online, địa chỉ, trạng thái và unread
/chat name|number|id   Chọn peer bằng tên, số từ /list hoặc IP:port
Văn bản bình thường    Gửi tin nhắn cho peer đang chọn
/send file_path        Gửi file; hỗ trợ đường dẫn có khoảng trắng
/status online|away    Đổi trạng thái qua UDP
/leave                 Đóng phiên chat hiện tại; giữ các peer/file khác
/quit                  Dừng ứng dụng (hoặc Ctrl+C)"""


def lan_ip():
    """Ask the routing table for an interface; UDP connect sends no packet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            address = probe.getsockname()[0]
        if not ipaddress.IPv4Address(address).is_loopback:
            return validate_ip(address)
    except OSError:
        pass
    for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        address = ipaddress.IPv4Address(result[4][0])
        if not address.is_loopback and not address.is_unspecified:
            return str(address)
    raise ValueError("Không tìm được IPv4 LAN; dùng ipconfig rồi chỉ định --ip IPv4")


class Console:
    def __init__(self, app, mode="LAN", output=None):
        self.app = app
        self.mode = mode
        self._output = output or (lambda text: print(text, flush=True))
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._worker = None
        self.active = None
        self.peers = {}
        self._indices = []
        self._revisions = {}
        self._displayed = {}
        self._unread = {}
        self._progress = {}

    def write(self, text):
        self._output(str(text))

    def prompt(self):
        return "> "

    def _name(self, pid):
        return self.peers.get(pid, {}).get("name", pid)

    def start(self):
        self._worker = threading.Thread(target=self._consume, name="console-events")
        self._worker.start()

    def stop(self):
        self._stop.set()
        if self._worker:
            self._worker.join(2)
            if self._worker.is_alive():
                raise RuntimeError("Luồng hiển thị CMD chưa dừng")

    def _consume(self):
        while not self._stop.is_set() or not self.app.events.empty():
            try:
                event = self.app.events.get(timeout=0.1)
            except queue.Empty:
                continue
            with self._lock:
                self.process_event(event)

    def process_event(self, event):
        kind = event["type"]
        if kind == "peer_upsert":
            peer = event["peer"]
            old = self.peers.get(peer["peer_id"])
            self.peers[peer["peer_id"]] = peer
            if old is None:
                self.write(f"[*] {peer['name']} is now online ({peer['peer_id']}).")
            elif old["status"] != peer["status"]:
                self.write(f"[*] {peer['name']}: {peer['status']}")
        elif kind == "peer_removed":
            old = self.peers.pop(event["peer_id"], None)
            if old:
                self.write(f"[*] {old['name']} is now offline ({event['peer_id']}).")
        elif kind == "conversation":
            self._conversation(event)
        elif kind == "status_changed":
            self.write(f"[*] Trạng thái của bạn: {event['status']}")
        elif kind == "connection_opened":
            self.write(f"[*] Connected to {event['name']}\n({event['peer_id']})")
        elif kind == "connection_closed":
            self.write(f"[*] TCP chat closed: {event['name']} ({event['peer_id']})")
        elif kind == "operation_failed":
            self.write(f"[!] {event['error']}")
        elif kind == "debug":
            self.write(f"[{event['timestamp']}] {event['message']}")
        elif kind.startswith("transfer_"):
            self._transfer(event)

    def _conversation(self, event):
        pid = event["peer_id"]
        if event["revision"] <= self._revisions.get(pid, -1):
            return
        self._revisions[pid] = event["revision"]
        if self.active == pid:
            shown = self._displayed.setdefault(pid, set())
            shown.intersection_update(m["id"] for m in event["messages"])
            for message in event["messages"]:
                if message["id"] not in shown and message.get("state", "sent") == "sent":
                    self._message(pid, message)
                    shown.add(message["id"])
        elif event["unread"] > self._unread.get(pid, 0):
            self.write(f"[*] New message from {self._name(pid)} ({event['unread']} unread)")
        self._unread[pid] = event["unread"]

    def _message(self, pid, message):
        sender = self.app.local_peer["name"] if message["outgoing"] else message.get("sender", self._name(pid))
        self.write(f"[{sender}] {message['text']}")

    def _transfer(self, event):
        tid = event["transfer_id"]
        label = f"{event['direction']} {event['filename']} [{tid[:8]}]"
        kind = event["type"]
        if kind == "transfer_started":
            self.write(f"[*] {label}: {event['total_bytes']} bytes ({event.get('stage', '')})")
        elif kind == "transfer_progress":
            percent = int(event["percent"])
            if self._progress.get(tid) != percent:
                self._progress[tid] = percent
                suffix = " - chờ xác nhận lưu file" if event.get("stage") == "awaiting_confirmation" else ""
                self.write(f"[*] {label}: {percent}%{suffix}")
        elif kind == "transfer_completed":
            self._progress.pop(tid, None)
            self.write(f"[*] {label}: 100% - File transfer completed. {event.get('path', event.get('saved_as', ''))}")
            if event.get("warning"):
                self.write(f"[!] {event['warning']}")
        elif kind in ("transfer_failed", "transfer_cancelled"):
            self._progress.pop(tid, None)
            self.write(f"[!] {label}: {event.get('error', kind)}")

    def list_peers(self):
        peers = self.app.discovery.get_peers()
        self.peers.update(peers)
        self._indices = sorted(peers, key=lambda pid: (peers[pid]["name"].casefold(), pid))
        self.write("========== ONLINE USERS ==========")
        for index, pid in enumerate(self._indices, 1):
            peer = peers[pid]
            unread = self.app.chat.get_conversation(pid)["unread"]
            self.write(f"{index}. {peer['name']} | {pid} | {peer['status']} | Unread: {unread}")
        if not peers:
            self.write("Chưa có peer. Chờ presence UDP khoảng 3 giây.")
        self.write("==================================")

    def _find_peer(self, query):
        peers = self.app.discovery.get_peers()
        self.peers.update(peers)
        if query in peers:
            return query
        if query.isascii() and query.isdecimal():
            if not self._indices:
                self.list_peers()
            index = int(query) - 1
            if not 0 <= index < len(self._indices) or self._indices[index] not in peers:
                raise ValueError("Số peer không hợp lệ hoặc peer đã offline; dùng /list")
            return self._indices[index]
        matches = [pid for pid, peer in peers.items() if peer["name"] == query]
        if len(matches) > 1:
            raise ValueError("Tên bị trùng; dùng /list rồi /chat number hoặc /chat IP:port")
        if not matches:
            raise ValueError("Không tìm thấy peer; dùng /list")
        return matches[0]

    def handle_line(self, line):
        """Return False only for /quit. Commands never block on socket I/O."""
        with self._lock:
            try:
                return self._command(line)
            except (OSError, ValueError, RuntimeError, LookupError) as error:
                self.write(f"[!] {error}")
                return True

    def _command(self, line):
        if not line.strip():
            return True
        command, _, argument = line.strip().partition(" ")
        argument = argument.strip()
        if not command.startswith("/"):
            if self.active is None:
                raise ValueError("Chưa chọn người chat; dùng /chat name hoặc /chat number")
            self.app.chat.send_message(self.active, line)
            if self.app.discovery.local_peer["status"] == "away":
                try:
                    self.app.discovery.set_status("online")
                except (OSError, RuntimeError) as error:
                    self.write(f"[!] Đã xếp gửi tin nhắn nhưng chưa cập nhật online: {error}")
        elif command == "/help" and not argument:
            self.write(HELP)
        elif command == "/list" and not argument:
            self.list_peers()
        elif command == "/chat" and argument:
            if argument.startswith('"') and argument.endswith('"'):
                argument = argument[1:-1]
            pid = self._find_peer(argument)
            snapshot = self.app.chat.select_peer(pid)
            self.active = pid
            self._revisions[pid] = snapshot["revision"]
            self._unread[pid] = 0
            notice = f"[*] Switched to {self._name(pid)}"
            if snapshot["previous_unread"]:
                notice += f" — {snapshot['previous_unread']} unread:"
            self.write(notice)
            unread = [m for m in snapshot["messages"] if not m["outgoing"]]
            if snapshot["previous_unread"]:
                for message in unread[-snapshot["previous_unread"]:]:
                    self._message(pid, message)
                if snapshot["previous_unread"] > len(unread):
                    self.write("[*] Lịch sử chỉ giữ 500 tin gần nhất; tin cũ đã được loại.")
            self._displayed[pid] = {m["id"] for m in snapshot["messages"] if m.get("state", "sent") == "sent"}
        elif command == "/send" and argument:
            if self.active is None:
                raise ValueError("Chưa chọn người chat; dùng /chat trước khi gửi file")
            if argument.startswith('"'):
                if len(argument) < 2 or not argument.endswith('"'):
                    raise ValueError('Đường dẫn thiếu dấu " đóng')
                argument = argument[1:-1]
            self.app.files.send_file(self.app.resolve_peer(self.active), Path(argument))
        elif command == "/status" and argument in ("online", "away"):
            self.app.discovery.set_status(argument)
        elif command == "/leave" and not argument:
            if self.active:
                self.app.chat.leave_chat(self.active)
                self.active = None
            self.write("[*] Đã rời cuộc trò chuyện.")
        elif command == "/quit" and not argument:
            return False
        else:
            raise ValueError("Lệnh không hợp lệ hoặc thiếu tham số; dùng /help")
        return True

    def run(self):
        interactive = sys.stdin.isatty() and sys.stdout.isatty()
        session = None
        context = nullcontext()
        if interactive:
            try:
                from prompt_toolkit import PromptSession
                from prompt_toolkit.patch_stdout import patch_stdout
            except ImportError as error:
                raise RuntimeError("Cài giao diện CMD: python -m pip install -r requirements.txt") from error
            session = PromptSession()
            context = patch_stdout()
        local = self.app.local_peer
        with context:
            self.write(f"{local['name']}'s console\nLAN CHAT & FILE SHARING\nUsername: {local['name']}\nTCP: {local['peer_id']}\n"
                       f"UDP: {self.app.discovery.udp_port}\nMode: {self.mode}\nStatus: online\n"
                       f"Downloads: {self.app.files.downloads_dir}\nType /help to see available commands.")
            self.start()
            try:
                while True:
                    try:
                        line = session.prompt(self.prompt) if session else input(self.prompt())
                    except (EOFError, KeyboardInterrupt):
                        break
                    if not self.handle_line(line):
                        break
            finally:
                try:
                    self.app.shutdown()
                finally:
                    self.stop()
                    self.write("[*] Đã đóng ứng dụng.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="LAN Chat & File Sharing - Windows CMD")
    parser.add_argument("--name", required=True)
    parser.add_argument("--port", "--tcp-port", dest="port", type=int, default=5000)
    parser.add_argument("--local", action="store_true", help="UDP multicast trên loopback, nhiều CMD độc lập")
    parser.add_argument("--ip", help="IPv4 LAN; tự chọn theo route nếu bỏ trống")
    parser.add_argument("--broadcast", default="255.255.255.255", help="Broadcast address ở LAN mode")
    parser.add_argument("--udp-port", type=int, default=9999)
    parser.add_argument("--downloads", type=Path)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--file-rate", type=int, default=0, metavar="BYTES_PER_SECOND", help="Giới hạn gửi file để demo; 0 = không giới hạn")
    args = parser.parse_args(argv)
    try:
        name = validate_name(args.name)
        ip = "127.0.0.1" if args.local else validate_ip(args.ip) if args.ip else lan_ip()
        if args.local and args.ip and args.ip != ip:
            raise ValueError("--local chỉ dùng --ip 127.0.0.1")
        if not args.local and ipaddress.IPv4Address(ip).is_loopback:
            raise ValueError("LAN mode cần IPv4 LAN; dùng --local cho loopback")
        pid = peer_id(ip, args.port)
        if args.file_rate < 0:
            raise ValueError("--file-rate phải không âm")
        if not 1 <= args.udp_port <= 65535:
            raise ValueError("UDP port phải từ 1 đến 65535")
        broadcast = ipaddress.IPv4Address(args.broadcast)
        if broadcast.is_unspecified or broadcast.is_multicast:
            raise ValueError("--broadcast cần địa chỉ broadcast IPv4")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    local = {"peer_id": pid, "name": name, "ip": ip, "tcp_port": args.port,
             "status": "online", "last_seen": time.monotonic()}
    discovery = partial(LocalDiscovery if args.local else DiscoveryService,
                        udp_port=args.udp_port, debug=args.debug)
    if not args.local:
        discovery = partial(discovery, broadcast_address=str(broadcast))
    destination = args.downloads or DEFAULT_DOWNLOADS / f"{ip}_{args.port}"
    app = Application(local, partial(ChatService, debug=args.debug),
                      partial(FileTransferManager, downloads_dir=destination, rate_limit=args.file_rate),
                      discovery_factory=discovery, bind_host=ip if args.local else "0.0.0.0")
    try:
        app.start()
        Console(app, "LOCAL (UDP loopback multicast)" if args.local else "LAN").run()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Không chạy được LAN Chat: {error}\n")
    finally:
        app.shutdown()


if __name__ == "__main__":
    main()
