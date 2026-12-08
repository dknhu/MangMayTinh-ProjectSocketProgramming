"""Tk-independent configuration and state for the desktop frontend."""
from dataclasses import dataclass
from functools import partial
import ipaddress
import json
import os
from pathlib import Path
import queue
import threading
import time

from .application import Application
from .chat import ChatService
from .cli import lan_ip
from .discovery import DiscoveryService, LocalDiscovery, validate_ip, validate_name
from .file_transfer import DEFAULT_DOWNLOADS, FileTransferManager
from .protocol import peer_id


@dataclass(frozen=True)
class Settings:
    name: str
    mode: str = "LAN"
    port: str = "5000"
    ip: str = ""
    broadcast: str = "255.255.255.255"
    udp: str = "9999"
    downloads: str = ""
    rate: str = "0"
    debug: bool = False

    def create(self):
        name = validate_name(self.name)
        if self.mode not in ("LAN", "Local"):
            raise ValueError("Chọn LAN hoặc Local")
        local = self.mode == "Local"
        ip = "127.0.0.1" if local else validate_ip(self.ip) if self.ip else lan_ip()
        if local and self.ip and self.ip != ip:
            raise ValueError("Local mode chỉ dùng 127.0.0.1")
        if not local and ipaddress.IPv4Address(ip).is_loopback:
            raise ValueError("Dùng Local mode cho địa chỉ loopback")
        port, udp, rate = int(self.port), int(self.udp), int(self.rate)
        pid = peer_id(ip, port)
        if not 1 <= udp <= 65535 or rate < 0:
            raise ValueError("UDP: 1–65535; tốc độ file phải ≥ 0")
        broadcast = ipaddress.IPv4Address(self.broadcast)
        if broadcast.is_unspecified or broadcast.is_multicast:
            raise ValueError("Broadcast phải là địa chỉ IPv4 hợp lệ")
        peer = dict(peer_id=pid, name=name, ip=ip, tcp_port=port,
                    status="online", last_seen=time.monotonic())
        discovery = partial(LocalDiscovery if local else DiscoveryService,
                            udp_port=udp, debug=self.debug)
        if not local:
            discovery = partial(discovery, broadcast_address=str(broadcast))
        return Application(peer, partial(ChatService, debug=self.debug),
                           partial(FileTransferManager, rate_limit=rate,
                                   downloads_dir=Path(self.downloads) if self.downloads else
                                   DEFAULT_DOWNLOADS / f"{ip}_{port}"),
                           discovery_factory=discovery, bind_host=ip if local else "0.0.0.0")


@dataclass
class Draft:
    text: str = ""
    cursor: str = "1.0"
    selection: tuple = ()
    scroll: float = 0.0
    generation: int = 0


class State:
    def __init__(self):
        self.peers = {}
        self.conversations = {}
        self.drafts = {}
        self.transfers = {}
        self.active = None

    def conversation(self, event):
        pid = event["peer_id"]
        old = self.conversations.get(pid)
        if old and event["revision"] <= old["revision"]:
            return False
        self.conversations[pid] = event
        return True

    def draft(self, pid):
        return self.drafts.setdefault(pid, Draft())

    def accepted(self, pid, generation, text):
        draft = self.draft(pid)
        if draft.generation != generation or draft.text != text:
            return False
        self.drafts[pid] = Draft(generation=generation + 1)
        return True


class Commands:
    """One bounded-lifetime worker, ordered commands, UI-thread result callbacks."""
    def __init__(self):
        self.requests = queue.Queue()
        self.results = queue.Queue()
        self.thread = threading.Thread(target=self._run, name="gui-commands", daemon=True)
        self.thread.start()

    def submit(self, operation, callback):
        self.requests.put((operation, callback))

    def _run(self):
        while True:
            item = self.requests.get()
            if item is None:
                return
            operation, callback = item
            try:
                result, error = operation(), None
            except Exception as exc:
                result, error = None, exc
            self.results.put((callback, result, error))

    def stop(self):
        self.requests.put(None)


class Preferences:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LanChat" / "ui.json"

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return (data.get("theme") if data.get("theme") in ("light", "dark") else "light",
                    data.get("reduced_motion") is True)
        except (OSError, ValueError, AttributeError):
            return "light", False

    def write(self, theme, reduced_motion):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(dict(theme=theme, reduced_motion=bool(reduced_motion))), encoding="utf-8")
        temporary.replace(self.path)
