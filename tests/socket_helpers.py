"""TCP file listener used only by the file-transfer tests."""

import socket
import threading

from src.file_transfer import FileTransferManager
from src.protocol import recv_frame


class FileListener:
    """Minimal FILE-only listener exercising the documented OPEN handoff."""
    def __init__(self, manager, host="0.0.0.0", port=0):
        self.manager = manager
        self._stopping = threading.Event()
        self._lock = threading.Lock()
        self._pending = set()
        self._handlers = set()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.sock.bind((host, port))
            self.sock.listen(16)
            self.sock.settimeout(0.2)
        except Exception:
            self.sock.close()
            raise
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._accept, name="test-file-listener")
        self.thread.start()

    def _accept(self):
        while not self._stopping.is_set():
            try:
                conn, address = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.settimeout(3)
            with self._lock:
                if self._stopping.is_set() or len(self._handlers) >= 16:
                    conn.close()
                    continue
                worker = threading.Thread(target=self._handle, args=(conn, address),
                                          name="test-open-handshake")
                self._pending.add(conn)
                self._handlers.add(worker)
                worker.start()

    def _handle(self, conn, address):
        transferred = False
        try:
            opening, _ = recv_frame(conn)
            if self._stopping.is_set():
                return
            with self._lock:
                if self._stopping.is_set():
                    return
                self._pending.discard(conn)
                transferred = True  # Manager owns even a rejected handoff.
            self.manager.receive_file(conn, opening, address[0])
        except Exception as exc:
            if not self._stopping.is_set():
                self.manager.events.put({"type": "operation_failed", "error": str(exc)})
        finally:
            with self._lock:
                self._pending.discard(conn)
                self._handlers.discard(threading.current_thread())
            if not transferred:
                conn.close()

    def stop(self):
        self._stopping.set()
        self.sock.close()
        self.thread.join(2)
        with self._lock:
            pending, handlers = list(self._pending), list(self._handlers)
        for conn in pending:
            FileTransferManager._close(conn)
        for worker in handlers:
            worker.join(4)
        if self.thread.is_alive() or any(worker.is_alive() for worker in handlers):
            raise TimeoutError("Listener thử nghiệm chưa dừng")
