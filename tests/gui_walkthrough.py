"""Optional visual walkthrough with TWO real Local-mode GUI peers.

Run from repository root: python -B -X utf8 tests/gui_walkthrough.py
All displayed messages travel over production TCP. Close both windows to exit.
"""
from pathlib import Path
import socket
import sys
import tempfile
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.gui import Messenger
from src.gui_model import Preferences


def port(kind=socket.SOCK_STREAM):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    folder = tempfile.TemporaryDirectory(prefix="lanchat-walkthrough-")
    root = tk.Tk()
    second_root = tk.Toplevel(root)
    first = Messenger(root, Preferences(Path(folder.name)/"a.json"))
    second = Messenger(second_root, Preferences(Path(folder.name)/"b.json"))
    udp = port(socket.SOCK_DGRAM)
    for ui, name in ((first, "Thiên Trí"), (second, "Khánh Như")):
        for key, value in dict(name=name, mode="Local", port=str(port()), udp=str(udp),
                               downloads=str(Path(folder.name)/name), rate="262144").items():
            ui.fields[key].set(value)
        ui.start()

    def send(ui, text):
        ui.composer.insert("1.0", text)
        ui.send()

    def ready():
        if not all(ui.app and hasattr(ui, "composer") for ui in (first, second)):
            root.after(100, ready)
            return
        aid, bid = first.app.local_peer["peer_id"], second.app.local_peer["peer_id"]
        if bid not in first.state.peers or aid not in second.state.peers:
            root.after(100, ready)
            return
        first.select(bid)
        second.select(aid)
        root.title("LAN Chat · Ombre · Visual check")
        second_root.title("LAN Chat · Local peer")
        root.after(300, lambda: send(second, "Trí ơi, mình đã cập nhật phần UDP rồi nhé 👋"))
        root.after(900, lambda: send(first, "Tuyệt! Mình đang kiểm tra giao diện mới.\nTin nhắn và file đều chạy qua socket thật."))
        root.after(1600, lambda: send(second, "Vậy mình cùng kiểm tra bản nháp tiếng Việt và dark mode nhé."))
        root.after(2300, lambda: first.composer.insert("1.0", "Mình đang viết dở một tin nhắn…"))
        root.after(2900, lambda: send(second, "Tin mới này không làm mất nội dung bạn đang nhập."))
        def file():
            path = Path(folder.name)/"ghi-chú.txt"
            path.write_text("Kiểm tra truyền file thật qua TCP.\n", encoding="utf-8")
            second.send_file(aid, str(path))
        root.after(3500, file)
        second_root.withdraw()
        root.lift()

    original_close = first.close
    def close():
        if second.app:
            # Shutdown still runs on the shared frontend command worker.
            second.close()
        original_close()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(100, ready)
    try:
        root.mainloop()
    finally:
        for ui in (second, first):
            if ui.app:
                ui.app.shutdown()
            ui.commands.stop()
            ui.commands.thread.join(5)
        folder.cleanup()


if __name__ == "__main__":
    main()
