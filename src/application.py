"""Compose UDP discovery, TCP chat and file transfer for the console."""

import queue
import threading

from .discovery import DiscoveryService


class Application:
    def __init__(self, local_peer, chat_factory, file_factory,
                 discovery_factory=DiscoveryService, bind_host=None):
        self.events = queue.Queue()
        self.local_peer = local_peer
        self._shutdown_lock = threading.Lock()
        self.discovery = discovery_factory(local_peer, self.events)
        self.files = file_factory(local_peer, self.events)
        try:
            self.chat = chat_factory(
                local_peer, self.events, self.resolve_peer,
                self.files.receive_file, bind_host=bind_host or local_peer["ip"],
            )
        except Exception as construction_error:
            try:
                self.files.stop_transfers()
            except Exception as cleanup_error:
                raise RuntimeError(
                    f"Chat construction failed: {construction_error}; "
                    f"file cleanup failed: {cleanup_error}"
                ) from construction_error
            raise

    def resolve_peer(self, pid):
        try:
            return self.discovery.get_peers()[pid]
        except KeyError as error:
            raise ValueError(f"Peer is no longer present: {pid}") from error

    def start(self):
        try:
            # The fixed nonzero port and concrete bind IP are the advertised endpoint.
            # start_listener must raise synchronously when bind/listen fails.
            self.chat.start_listener()
            self.discovery.start_discovery()
        except Exception as startup_error:
            try:
                self.shutdown()
            except Exception as cleanup_error:
                raise RuntimeError(
                    f"Startup failed: {startup_error}; cleanup failed: {cleanup_error}"
                ) from startup_error
            raise

    def shutdown(self):
        with self._shutdown_lock:
            errors = []
            for label, stop in (
                ("discovery", self.discovery.stop_discovery),
                ("chat", self.chat.stop_listener),
                ("files", self.files.stop_transfers),
            ):
                try:
                    stop()
                except Exception as error:
                    errors.append(f"{label}: {error}")
            if errors:
                raise RuntimeError("; ".join(errors))
