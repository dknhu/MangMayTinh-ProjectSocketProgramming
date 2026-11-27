"""TCP chat, conversation state, and OPEN routing for the shared listener."""

from collections import deque
from dataclasses import dataclass, field
import socket
import threading
import time
from datetime import datetime

from .protocol import MAX_CONTROL_BYTES, ProtocolError, peer_id, recv_frame, send_frame

MAX_HISTORY = 500
OPEN_TIMEOUT = 3.0
MAX_HANDSHAKES = 16


class _OpenReader:
    """Give the existing frame parser one deadline across all its recv calls."""

    def __init__(self, sock, deadline):
        self.sock = sock
        self.deadline = deadline

    def recv(self, count):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Quá 3 giây để nhận OPEN")
        self.sock.settimeout(remaining)
        data = self.sock.recv(count)
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Quá 3 giây để nhận OPEN")
        return data


@dataclass
class _Conversation:
    messages: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    unread: int = 0
    revision: int = 0
    next_id: int = 1


@dataclass(eq=False)
class _Session:
    sock: socket.socket
    name: str
    rank: tuple
    retiring: bool = False
    write_lock: threading.Lock = field(default_factory=threading.Lock)
    retire_sent: bool = False
    handover: threading.Event = field(default_factory=threading.Event)
    remote_drained: bool = False


class ChatService:
    """Expose quick GUI callbacks and run socket I/O on background workers."""

    def __init__(self, local_peer, event_queue, resolve_peer, file_receiver,
                 bind_host="0.0.0.0", debug=False):
        self._local = dict(local_peer)
        if self._local["peer_id"] != peer_id(self._local["ip"], self._local["tcp_port"]):
            raise ValueError("local_peer.peer_id phải khớp IP:TCP port")
        self._events = event_queue
        self._resolve_peer = resolve_peer
        self._file_receiver = file_receiver
        self._bind_host = bind_host
        self._lock = threading.Lock()
        self._listener = None
        self._stopped = False
        self._workers = set()
        self._sockets = set()
        self._handshakes = threading.BoundedSemaphore(MAX_HANDSHAKES)
        self._sessions = {}
        self._outboxes = {}
        self._conversations = {}
        self._active = None
        self.debug = debug

    def _debug(self, message):
        if self.debug:
            self._events.put_nowait({"type": "debug", "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                                    "message": message, "monotonic": time.monotonic()})

    def start_listener(self):
        with self._lock:
            if self._stopped:
                raise RuntimeError("ChatService đã dừng")
            if self._listener is not None:
                return
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                listener.bind((self._bind_host, self._local["tcp_port"]))
                listener.listen()
                listener.settimeout(0.25)
                self._listener = listener
                self._start_worker(self._accept, listener)
            except BaseException:
                self._listener = None
                listener.close()
                raise

    def stop_listener(self):
        with self._lock:
            self._stopped = True
            listener, self._listener = self._listener, None
            sockets = tuple(self._sockets)
            workers = tuple(self._workers)
        self._close(listener)
        for sock in sockets:
            self._close(sock)
        deadline = time.monotonic() + 5
        for worker in workers:
            if worker is not threading.current_thread():
                worker.join(max(0, deadline - time.monotonic()))
                if worker.is_alive():
                    raise RuntimeError("Luồng chat chưa dừng đúng hạn")

    def select_peer(self, peer_id):
        with self._lock:
            self._require_running()
            self._active = peer_id
            if peer_id is not None:
                unread = self._conversation(peer_id).unread
                self._conversation(peer_id).unread = 0
                snapshot = self._publish(peer_id)
                if self._current_session(peer_id) is None and peer_id not in self._outboxes:
                    self._enqueue(peer_id, (None, b""))
                return {**snapshot, "previous_unread": unread}

    def send_message(self, peer_id, text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Tin nhắn không được để trống")
        payload = text.encode("utf-8")
        if len(payload) > MAX_CONTROL_BYTES:
            raise ValueError("Tin nhắn vượt quá 64 KiB UTF-8")
        with self._lock:
            self._require_running()
            message = {"text": text, "outgoing": True, "state": "pending"}
            self._enqueue(peer_id, (message, payload))
            self._append_message(peer_id, message)
            self._publish(peer_id)

    def _append_message(self, pid, message):
        conversation = self._conversation(pid)
        message["id"] = conversation.next_id
        conversation.next_id += 1
        conversation.messages.append(message)

    def get_conversation(self, pid):
        """Return a locked snapshot for non-GUI consumers such as the CLI."""
        with self._lock:
            conversation = self._conversations.get(pid)
            if conversation is None:
                return {"revision": 0, "unread": 0, "messages": []}
            return {"revision": conversation.revision, "unread": conversation.unread,
                    "messages": [dict(m) for m in conversation.messages]}

    def leave_chat(self, peer_id):
        with self._lock:
            self._require_running()
            if self._active == peer_id:
                self._active = None
            outbox = self._outboxes.pop(peer_id, ())
            cancelled = [message for message, _ in outbox if message is not None]
            for message in cancelled:
                message["state"] = "failed"
            if cancelled:
                self._publish(peer_id)
                self._error(f"Đã hủy lệnh gửi đang chờ tới {peer_id}")
            sessions = self._sessions.pop(peer_id, ())
            if sessions:
                self._start_worker(self._leave, sessions)

    def _require_running(self):
        if self._listener is None:
            raise RuntimeError("TCP listener chưa chạy")

    def _conversation(self, pid):
        return self._conversations.setdefault(pid, _Conversation())

    def _publish(self, pid):
        # Caller holds the state lock so revision and snapshot stay in order.
        conversation = self._conversation(pid)
        conversation.revision += 1
        snapshot = {
            "type": "conversation", "peer_id": pid, "revision": conversation.revision,
            "unread": conversation.unread,
            "messages": [dict(message) for message in conversation.messages],
        }
        self._events.put_nowait(snapshot)
        return snapshot

    def _error(self, error):
        self._events.put_nowait({"type": "operation_failed", "error": str(error)})

    def _start_worker(self, target, *args):
        # Register and start under the state lock before stop can take a snapshot.
        def run():
            try:
                target(*args)
            finally:
                with self._lock:
                    self._workers.discard(threading.current_thread())

        worker = threading.Thread(target=run, name=f"chat-{target.__name__[1:]}", daemon=True)
        self._workers.add(worker)
        try:
            worker.start()
        except RuntimeError:
            self._workers.discard(worker)
            raise

    @staticmethod
    def _close(sock):
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    def _release(self, sock):
        with self._lock:
            self._sockets.discard(sock)
        self._close(sock)

    def _accept(self, listener):
        while True:
            try:
                conn, (source_ip, _) = listener.accept()
                deadline = time.monotonic() + OPEN_TIMEOUT
            except socket.timeout:
                continue
            except OSError as exc:
                with self._lock:
                    if not self._stopped:
                        self._error(exc)
                return
            with self._lock:
                if self._stopped or not self._handshakes.acquire(blocking=False):
                    conn.close()
                    continue
                self._sockets.add(conn)
                try:
                    self._start_worker(self._incoming, conn, source_ip, deadline)
                except RuntimeError as exc:
                    self._handshakes.release()
                    self._sockets.remove(conn)
                    conn.close()
                    self._error(exc)

    def _incoming(self, conn, source_ip, deadline):
        handed_off = False
        session = None
        try:
            opening, _ = recv_frame(_OpenReader(conn, deadline))
            purpose = opening.get("purpose")
            if opening["type"] != "OPEN" or purpose not in ("chat", "file"):
                raise ProtocolError("Frame đầu phải là OPEN chat hoặc file")
            with self._lock:
                if self._stopped:
                    return
                if purpose == "file":
                    conn.settimeout(None)
                    self._sockets.remove(conn)
                    handed_off = True
                else:
                    pid = peer_id(source_ip, opening.get("tcp_port"))
                    name = opening.get("name")
                    if (opening.get("peer_id") != pid or pid == self._local["peer_id"]
                            or not isinstance(name, str) or not name.strip()):
                        raise ProtocolError("Danh tính peer trong OPEN không hợp lệ")
                    conn.settimeout(None)
                    session = _Session(conn, name, (pid, conn.getpeername()[1]))
                    self._register_session(pid, session)
        except (OSError, ValueError) as exc:
            with self._lock:
                if not self._stopped:
                    self._error(exc)
        finally:
            self._handshakes.release()
            if not handed_off and session is None:
                self._release(conn)
        if handed_off:
            try:
                self._file_receiver(conn, opening, source_ip)
            except Exception as exc:
                self._error(exc)
        elif session is not None:
            self._receive(pid, session)

    def _enqueue(self, pid, item):
        outbox = self._outboxes.get(pid)
        if outbox is None:
            outbox = deque()
            self._outboxes[pid] = outbox
            try:
                self._start_worker(self._send, pid, outbox)
            except RuntimeError:
                del self._outboxes[pid]
                raise
        outbox.append(item)

    def _current_session(self, pid):
        # Caller holds the state lock. Retiring sockets only drain incoming data.
        return next((session for session in self._sessions.get(pid, ())
                     if not session.retiring), None)

    def _register_session(self, pid, session):
        # Both endpoints see the same initiator ID and ephemeral source port.
        sessions = self._sessions.setdefault(pid, [])
        current = self._current_session(pid)
        sessions.append(session)
        self._events.put_nowait({"type": "connection_opened", "peer_id": pid, "name": session.name})
        self._debug(f"TCP OPEN {session.sock.getsockname()} <-> {session.sock.getpeername()} peer={pid}")
        if current is None:
            return
        loser = max((current, session), key=lambda candidate: candidate.rank)
        loser.retiring = True
        self._start_worker(self._retire, loser)

    def _retire(self, session):
        # Marker follows every old MSG under the same write lock. The peer
        # acknowledges it only after publishing those messages, so a new
        # connection cannot overtake data still being read on this one.
        with session.write_lock:
            try:
                if not session.retire_sent:
                    send_frame(session.sock, {"type": "BYE", "reason": "retire"})
                    session.retire_sent = True
            except OSError:
                pass

    def _await_handover(self, pid, current):
        with self._lock:
            previous = [s for s in self._sessions.get(pid, ()) if s is not current and s.retiring]
        deadline = time.monotonic() + OPEN_TIMEOUT
        for old in previous:
            if not old.handover.wait(max(0, deadline - time.monotonic())) or not old.remote_drained:
                raise ConnectionError("Không xác nhận được thứ tự tin khi đổi kết nối TCP")

    def _send(self, pid, outbox):
        while True:
            with self._lock:
                if self._outboxes.get(pid) is not outbox:
                    return
                if not outbox:
                    del self._outboxes[pid]
                    return
                message, payload = outbox.popleft()
                session = self._current_session(pid)
            try:
                while True:
                    if session is None:
                        session = self._connect(pid, outbox)
                    self._await_handover(pid, session)
                    with session.write_lock:
                        with self._lock:
                            if self._stopped or self._outboxes.get(pid) is not outbox:
                                raise ConnectionAbortedError("Phiên chat đã đóng")
                            current = self._current_session(pid)
                            if session is not current:
                                session = current
                                continue
                        if message is not None:
                            send_frame(session.sock, {"type": "MSG"}, payload)
                        break
            except (OSError, ValueError, LookupError, RuntimeError) as exc:
                if session is not None:
                    self._drop(pid, session)
                with self._lock:
                    if not self._stopped and self._outboxes.get(pid) is outbox:
                        self._error(f"Chat với {pid}: {exc}")
                state = "failed"
            else:
                state = "sent"
            if message is not None:
                with self._lock:
                    message["state"] = state
                    self._publish(pid)

    def _connect(self, pid, outbox):
        peer = self._resolve_peer(pid)
        if peer is None or peer.get("status") == "offline":
            raise ConnectionError("Peer đã offline")
        address = (peer["ip"], peer["tcp_port"])
        if peer_id(*address) != pid or pid == self._local["peer_id"]:
            raise ValueError("Địa chỉ peer không hợp lệ")
        name = peer["name"]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self._lock:
                if self._stopped or self._outboxes.get(pid) is not outbox:
                    raise ConnectionError("Phiên chat đã đóng")
                self._sockets.add(sock)
            sock.settimeout(3)
            # OPEN identity must match the source IP selected by --ip.
            sock.bind((self._local["ip"], 0))
            sock.connect(address)
            send_frame(sock, {"type": "OPEN", "purpose": "chat",
                              "peer_id": self._local["peer_id"], "name": self._local["name"],
                              "tcp_port": self._local["tcp_port"]})
            sock.settimeout(None)
            session = _Session(sock, name, (self._local["peer_id"], sock.getsockname()[1]))
            with self._lock:
                if self._stopped or self._outboxes.get(pid) is not outbox:
                    raise ConnectionError("Phiên chat đã đóng")
                self._register_session(pid, session)
                try:
                    self._start_worker(self._receive, pid, session)
                except RuntimeError:
                    self._sessions[pid].remove(session)
                    raise
        except BaseException:
            self._release(sock)
            raise
        return session

    def _receive(self, pid, session):
        try:
            while True:
                header, payload = recv_frame(session.sock)
                if header["type"] == "BYE":
                    if header.get("reason") == "retire":
                        with self._lock:
                            session.retiring = True
                        self._retire(session)
                        with session.write_lock:
                            send_frame(session.sock, {"type": "BYE", "reason": "drained"})
                        continue
                    if header.get("reason") == "drained" and session.retiring:
                        session.remote_drained = True
                        session.handover.set()
                        with session.write_lock:
                            session.sock.shutdown(socket.SHUT_WR)
                        continue
                    with self._lock:
                        if (not self._stopped and not session.retiring
                                and session in self._sessions.get(pid, ())):
                            self._error(f"{session.name} đã rời phiên chat")
                    return
                if header["type"] != "MSG":
                    raise ProtocolError("Phiên chat chỉ nhận MSG hoặc BYE")
                text = payload.decode("utf-8")
                with self._lock:
                    if self._stopped or session not in self._sessions.get(pid, ()):
                        return
                    conversation = self._conversation(pid)
                    self._append_message(pid, {
                        "text": text, "sender": session.name, "outgoing": False,
                    })
                    if self._active != pid:
                        conversation.unread += 1
                    self._publish(pid)
        except (OSError, ValueError) as exc:
            with self._lock:
                if (not self._stopped and not session.retiring
                        and session in self._sessions.get(pid, ())):
                    self._error(f"Chat với {session.name}: {exc}")
        finally:
            self._drop(pid, session)

    def _drop(self, pid, session):
        session.handover.set()  # Also unblock a sender during leave/stop/error.
        with self._lock:
            sessions = self._sessions.get(pid)
            if sessions and session in sessions:
                sessions.remove(session)
                if not sessions:
                    del self._sessions[pid]
                    self._events.put_nowait({"type": "connection_closed", "peer_id": pid, "name": session.name})
            self._debug(f"TCP CLOSE peer={pid} rank={session.rank}")
        with session.write_lock:
            self._release(session.sock)

    def _leave(self, sessions):
        for session in sessions:
            try:
                with session.write_lock:
                    send_frame(session.sock, {"type": "BYE"})
            except OSError:
                pass
            finally:
                self._release(session.sock)
