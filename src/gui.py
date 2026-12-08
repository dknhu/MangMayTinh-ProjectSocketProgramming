"""Warm-paper desktop messenger, backed by the same services as the CLI."""
import os
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .gui_model import Commands, Draft, Preferences, Settings, State
from .gui_widgets import History, PaperRule, THEMES, TypingDots


class Messenger:
    def __init__(self, root, preferences=None):
        self.root = root
        self.preferences = preferences or Preferences()
        self.theme, reduced = self.preferences.read()
        self.motion = tk.BooleanVar(root, reduced)
        self.state = State()
        self.commands = Commands()
        self.app = None
        self.closing = False
        self.finished = False
        self.starting = False
        self.pending = set()
        self.scrolls = {}
        self.styles = ttk.Style(root)
        self.styles.theme_use("clam")
        self.roles = {}
        self.paper_rules = []
        self.root.title("LAN Chat · Paper")
        self.root.geometry("1100x760")
        self.root.minsize(860, 620)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.option_add("*Font", "{Segoe UI} 10")
        self.error = tk.StringVar(root)
        self.apply_theme()
        self.startup()
        self.poll_job = self.root.after(40, self.poll)
        self.root.bind("<Control-l>", lambda e: self.search_entry.focus_set() if self.app else None)
        self.root.bind("<Control-o>", lambda e: self.attach() if self.app else None)
        self.root.bind("<Control-r>", lambda e: self.recover_last() if self.app else None)
        self.root.bind("<F1>", lambda e: self.help())

    def frame(self, parent, role="surface", **kwargs):
        widget = tk.Frame(parent, bg=THEMES[self.theme][role], **kwargs)
        self.roles[widget] = (role, None)
        return widget

    def label(self, parent, text="", role="surface", fg="text", **kwargs):
        widget = tk.Label(parent, text=text, bg=THEMES[self.theme][role], fg=THEMES[self.theme][fg], **kwargs)
        self.roles[widget] = (role, fg)
        return widget

    def paper_rule(self, parent):
        rule = PaperRule(parent)
        rule.theme = THEMES[self.theme]
        self.paper_rules.append(rule)
        return rule

    def button(self, parent, text, command, primary=False):
        return ttk.Button(parent, text=text, command=command, style="Primary.TButton" if primary else "TButton")

    def apply_theme(self):
        t = THEMES[self.theme]
        self.root.configure(bg=t["bg"])
        s = self.styles
        s.configure(".", background=t["surface"], foreground=t["text"], font=("Segoe UI", 10), bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"])
        s.configure("TButton", padding=(12, 8), background=t["elevated"], borderwidth=1, relief="raised", focusthickness=2, focuscolor=t["accent"])
        s.map("TButton", background=[("disabled", t["elevated"]), ("pressed", t["selected"]), ("active", t["incoming"])], foreground=[("disabled", t["muted"])])
        s.configure("Primary.TButton", background=t["outgoing"], foreground=t["on_accent"], padding=(18, 10))
        s.map("Primary.TButton", background=[("disabled", t["elevated"]), ("pressed", t["outgoing"]), ("active", t["hover"])], foreground=[("disabled", t["muted"])])
        s.configure("Composer.TButton", padding=(12, 12), font=("Segoe UI", 10, "bold"))
        s.configure("Send.Primary.TButton", padding=(18, 12), font=("Segoe UI", 11, "bold"))
        s.configure("TEntry", fieldbackground=t["elevated"], foreground=t["text"], insertcolor=t["text"], padding=9)
        s.map("TEntry", bordercolor=[("focus", t["accent"])])
        s.configure("TCombobox", fieldbackground=t["elevated"], foreground=t["text"], padding=7, arrowcolor=t["text"])
        s.map("TCombobox", bordercolor=[("focus", t["accent"])], selectbackground=[("readonly", t["elevated"])], selectforeground=[("readonly", t["text"])], fieldbackground=[("readonly", t["elevated"])], foreground=[("readonly", t["text"])])
        s.configure("Treeview", background=t["surface"], fieldbackground=t["surface"], foreground=t["text"], rowheight=72, borderwidth=0, font=("Segoe UI", 10))
        s.map("Treeview", background=[("selected", t["selected"])], foreground=[("selected", t["text"])])
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Files.Treeview", rowheight=48, font=("Segoe UI", 10), background=t["elevated"], fieldbackground=t["elevated"])
        s.configure("Horizontal.TProgressbar", background=t["accent"], troughcolor=t["elevated"], borderwidth=0)
        for scrollbar in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            s.configure(scrollbar, background=t["elevated"], troughcolor=t["bg"], arrowcolor=t["muted"], bordercolor=t["bg"])
            s.map(scrollbar, background=[("active", t["incoming"])])
        self.root.option_add("*TCombobox*Listbox.background", t["elevated"])
        self.root.option_add("*TCombobox*Listbox.foreground", t["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", t["selected"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", t["text"])
        for rule in self.paper_rules[:]:
            if rule.winfo_exists():
                rule.theme = t
                rule.draw()
            else:
                self.paper_rules.remove(rule)
        for widget, (background, foreground) in list(self.roles.items()):
            if widget.winfo_exists():
                widget.configure(bg=t[background])
                if foreground:
                    widget.configure(fg=t[foreground])
            else:
                del self.roles[widget]
        if hasattr(self, "composer"):
            self.composer.configure(bg=t["elevated"], fg=t["text"], insertbackground=t["text"], selectbackground=t["outgoing"], selectforeground=t["on_accent"], highlightbackground=t["border"], highlightcolor=t["accent"])
            self.history.theme = t
            self.history.draw()
            self.typing.configure(bg=t["surface"])
        if hasattr(self, "theme_button"):
            self.theme_button.configure(text="☀ Sáng" if self.theme == "dark" else "☾ Tối")

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.apply_theme()
        self.save_preferences()

    def save_preferences(self):
        try:
            self.preferences.write(self.theme, self.motion.get())
        except OSError as exc:
            self.error.set(f"Không lưu được tùy chọn giao diện: {exc}")

    def startup(self):
        self.start_frame = self.frame(self.root, "bg")
        self.start_frame.pack(fill="both", expand=True)
        canvas = tk.Canvas(self.start_frame, highlightthickness=0, bg=THEMES[self.theme]["bg"])
        self.roles[canvas] = ("bg", None)
        scroll = ttk.Scrollbar(self.start_frame, command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(fill="both", expand=True)
        card = self.frame(canvas, padx=38, pady=22)
        card_id = canvas.create_window(0, 0, window=card, anchor="n")
        def layout(event=None):
            width, height = canvas.winfo_width(), canvas.winfo_height()
            canvas.itemconfigure(card_id, width=max(620, int(width*.8)))
            top = max(20, (height-card.winfo_reqheight())//2)
            canvas.coords(card_id, width//2, top)
            canvas.configure(scrollregion=(0, 0, width, max(height, card.winfo_reqheight()+40)))
        canvas.bind("<Configure>", layout)
        card.bind("<Configure>", layout)
        self.label(card, "LAN Chat /", fg="accent", font=("Cambria", 12, "bold")).pack(anchor="w")
        self.paper_rule(card).pack(fill="x", pady=(12, 4))
        self.label(card, "Gần nhau hơn, trong cùng mạng.", font=("Cambria", 25, "bold")).pack(anchor="w", pady=(10, 6))
        self.label(card, "Trò chuyện & chia sẻ file trực tiếp • Không cần máy chủ", fg="muted").pack(anchor="w", pady=(0, 18))
        self.fields = {}
        form = self.frame(card)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        def field(parent, row, key, title, default):
            self.label(parent, title, anchor="w").grid(row=row, column=0, sticky="w", padx=(0, 20), pady=4)
            var = tk.StringVar(self.root, default)
            self.fields[key] = var
            entry = ttk.Entry(parent, textvariable=var)
            entry.grid(row=row, column=1, sticky="ew", pady=4)
            return entry
        name = field(form, 0, "name", "Tên hiển thị", "")
        self.fields["mode"] = tk.StringVar(self.root, "LAN")
        self.label(form, "Chế độ").grid(row=1, column=0, sticky="w")
        ttk.Combobox(form, textvariable=self.fields["mode"], values=("LAN", "Local"), state="readonly").grid(row=1, column=1, sticky="ew", pady=4)
        field(form, 2, "port", "Cổng TCP", "5000")
        advanced = self.frame(card)
        advanced.columnconfigure(1, weight=1)
        for row, (key, title, default) in enumerate((
                ("ip", "IPv4 (trống: tự tìm)", ""), ("broadcast", "Broadcast", "255.255.255.255"),
                ("udp", "Cổng UDP", "9999"), ("downloads", "Thư mục tải xuống", ""), ("rate", "File byte/s (0: không giới hạn)", "0"))):
            field(advanced, row, key, title, default)
        self.debug = tk.BooleanVar(self.root, False)
        ttk.Checkbutton(advanced, text="Debug", variable=self.debug).grid(row=5, column=1, sticky="w")
        def expand():
            if advanced.winfo_manager():
                advanced.pack_forget()
                advanced_button.configure(text="▸ Cấu hình nâng cao")
            else:
                advanced.pack(fill="x", before=actions, pady=6)
                advanced_button.configure(text="▾ Cấu hình nâng cao")
        advanced_button = self.button(card, "▸ Cấu hình nâng cao", expand)
        advanced_button.pack(anchor="w", pady=8)
        actions = self.frame(card)
        actions.pack(fill="x", pady=8)
        self.start_button = self.button(actions, "Bắt đầu kết nối →", self.start, True)
        self.start_button.pack(side="left")
        self.theme_button = self.button(actions, "☾ Tối" if self.theme == "light" else "☀ Sáng", self.toggle_theme)
        self.theme_button.pack(side="right")
        self.label(card, textvariable=self.error, fg="danger", wraplength=640, justify="left").pack(fill="x", pady=5)
        name.focus_set()

    def start(self):
        if self.starting or self.closing:
            return
        settings = Settings(**{k:v.get().strip() for k,v in self.fields.items()}, debug=self.debug.get())
        self.starting = True
        self.start_button.configure(state="disabled", text="Đang kết nối…")
        self.error.set("")
        def operation():
            app = settings.create()
            app.start()
            return app
        def done(app, error):
            self.starting = False
            if error:
                self.error.set(str(error))
                self.start_button.configure(state="normal", text="Thử kết nối lại →")
                if self.closing:
                    self.finish()
                return
            self.app = app
            self.settings = settings
            if self.closing:
                self.shutdown()
                return
            self.start_frame.destroy()
            self.build_chat()
        self.commands.submit(operation, done)

    def build_chat(self):
        self.shell = self.frame(self.root, "bg")
        self.shell.pack(fill="both", expand=True)
        self.shell.columnconfigure(1, weight=1)
        self.shell.rowconfigure(0, weight=1)
        sidebar = self.frame(self.shell, width=285, padx=18, pady=20)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 1))
        sidebar.grid_propagate(False)
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(4, weight=1)
        self.label(sidebar, "LAN Chat /", fg="accent", font=("Cambria", 18, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 22))
        name = self.app.local_peer["name"]
        self.label(sidebar, f"{name[:2].upper()}   {name}", font=("Cambria", 12, "bold"), wraplength=245).grid(row=1, column=0, sticky="w")
        self.status = tk.StringVar(self.root, "online")
        status = ttk.Combobox(sidebar, textvariable=self.status, values=("online", "away"), state="readonly", width=12)
        status.grid(row=2, column=0, sticky="w", pady=(8, 20))
        status.bind("<<ComboboxSelected>>", self.change_status)
        self.search = tk.StringVar(self.root)
        searchbox = self.frame(sidebar)
        searchbox.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        self.label(searchbox, "Danh bạ · tên hoặc IP", fg="muted", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.search_entry = ttk.Entry(searchbox, textvariable=self.search)
        self.search_entry.pack(fill="x")
        self.search_entry.insert(0, "")
        self.search.trace_add("write", lambda *a: self.refresh_peers())
        self.peers = ttk.Treeview(sidebar, show="tree", selectmode="browse", takefocus=True)
        self.peers.column("#0", width=235, stretch=True)
        self.peers.grid(row=4, column=0, sticky="nsew")
        peer_scroll = ttk.Scrollbar(sidebar, command=self.peers.yview)
        peer_scroll.grid(row=4, column=1, sticky="ns")
        self.peers.configure(yscrollcommand=peer_scroll.set)
        self.peers.bind("<<TreeviewSelect>>", self.on_select)
        self.peer_empty = self.label(sidebar, "Đang tìm người trong mạng…\nTìm theo tên hoặc IP ở ô trên.", fg="muted", wraplength=245, justify="left")
        self.peer_empty.grid(row=5, column=0, sticky="w", pady=10)
        self.theme_button = self.button(sidebar, "☾ Tối", self.toggle_theme)
        self.theme_button.grid(row=6, column=0, sticky="ew", pady=4)
        self.button(sidebar, "Cấu hình & trợ giúp · F1", self.help).grid(row=7, column=0, sticky="ew", pady=4)
        self.label(sidebar, f"{self.settings.mode} · {self.app.local_peer['peer_id']}\nUDP {self.app.discovery.udp_port}",
                   fg="muted", font=("Segoe UI", 10), justify="left").grid(row=8, column=0, sticky="w", pady=(12, 0))
        main = self.frame(self.shell, "bg")
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        header = self.frame(main, padx=24, pady=14)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        self.paper_rule(header).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        titlebox = self.frame(header)
        titlebox.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.title = self.label(titlebox, "Không gian trò chuyện", width=1, anchor="w", font=("Cambria", 18, "bold"))
        self.title.pack(fill="x")
        self.subtitle = self.label(titlebox, "Chọn một người ở danh sách bên trái", width=1, anchor="w", fg="muted", font=("Segoe UI", 10))
        self.subtitle.pack(fill="x", pady=(4, 0))
        self.button(header, "Rời chat", self.leave).grid(row=0, column=1, padx=4)
        self.button(header, "Sao chép IP", self.copy_endpoint).grid(row=0, column=2, padx=4)
        historybox = self.frame(main, "bg")
        historybox.grid(row=1, column=0, sticky="nsew")
        self.history = History(historybox, self.recover, self.new_messages)
        scrollbar = ttk.Scrollbar(historybox, command=self.history.yview)
        self.history.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.history.pack(fill="both", expand=True)
        self.new_button = self.button(main, "Tin nhắn mới ↓", self.history.bottom)
        self.notice = self.label(main, textvariable=self.error, role="bg", fg="danger", wraplength=650, justify="left")
        self.notice.grid(row=3, column=0, sticky="ew", padx=25, pady=4)
        transferbar = self.frame(main, "bg", padx=20)
        transferbar.grid(row=4, column=0, sticky="ew")
        self.transfer_button = self.button(transferbar, "▸ File đã chia sẻ (0)", self.toggle_transfers)
        self.transfer_button.pack(side="left")
        self.button(transferbar, "Mở thư mục tải xuống", self.open_downloads).pack(side="right")
        self.transfer_panel = self.frame(main, padx=20, pady=4)
        self.transfer_rows = {}
        transfer_table = self.frame(self.transfer_panel)
        transfer_table.pack(fill="x")
        self.transfer_view = ttk.Treeview(transfer_table, columns=("file", "state"), show="", height=2, selectmode="browse", style="Files.Treeview")
        self.transfer_view.heading("file", text="File · người nhận/gửi")
        self.transfer_view.heading("state", text="Tiến độ / kết quả")
        self.transfer_view.column("file", width=220, minwidth=80)
        self.transfer_view.column("state", width=220, minwidth=80)
        self.transfer_view.bind("<Configure>", self.fit_transfer_columns)
        vertical = ttk.Scrollbar(transfer_table, command=self.transfer_view.yview)
        vertical.pack(side="right", fill="y")
        self.transfer_view.configure(yscrollcommand=vertical.set)
        self.transfer_view.pack(fill="x")
        self.transfer_view.bind("<Double-1>", self.transfer_details)
        self.transfer_view.bind("<Return>", self.transfer_details)
        transfer_actions = self.frame(self.transfer_panel)
        transfer_actions.pack(fill="x", pady=4)
        self.button(transfer_actions, "Chi tiết file", self.transfer_details).pack(side="left")
        self.cancel_button = self.button(transfer_actions, "Hủy file đang chọn", self.cancel_transfer)
        self.cancel_button.pack(side="right")
        self.cancel_button.configure(state="disabled")
        self.transfer_view.bind("<<TreeviewSelect>>", self.update_cancel)
        composebox = self.frame(main, padx=20, pady=10)
        composebox.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        self.typing = TypingDots(composebox)
        # Dormant until protocol negotiation exists; no empty decorative typing row.
        row = self.frame(composebox)
        row.pack(fill="x")
        row.columnconfigure(1, weight=1)
        self.attach_button = self.button(row, "+ File", self.attach)
        self.attach_button.configure(style="Composer.TButton")
        self.attach_button.grid(row=0, column=0, padx=(0, 10))
        self.composer = tk.Text(row, width=1, height=2, wrap="word", undo=True, relief="flat", padx=14, pady=12,
                                highlightthickness=1, font=("Segoe UI", 11), exportselection=False)
        self.composer.grid(row=0, column=1, sticky="nsew")
        self.composer.bind("<Return>", self.enter)
        self.composer.bind("<<Modified>>", self.edited)
        self.composer.bind("<Tab>", self.composer_tab)
        self.send_button = self.button(row, "Gửi ↑", self.send, True)
        self.send_button.configure(style="Send.Primary.TButton")
        self.send_button.grid(row=0, column=2, padx=(10, 0))
        self.label(composebox, "Enter gửi · Shift+Enter xuống dòng · Ctrl+O gửi file", fg="muted", font=("Segoe UI", 10)).pack(anchor="w", pady=(8, 0))
        self.downloads_label = self.label(composebox, f"Downloads: {self.app.files.downloads_dir}", fg="muted", width=1, anchor="w", font=("Segoe UI", 10))
        self.downloads_label.pack(fill="x", pady=(4, 0))
        self.apply_theme()
        self.set_enabled()
        self.refresh_peers()

    def edited(self, event=None):
        if self.composer.edit_modified():
            self.composer.edit_modified(False)
            if self.state.active:
                self.state.draft(self.state.active).generation += 1
            self.set_enabled()

    def composer_tab(self, event):
        # Respect ttk disabled-state traversal instead of focusing a disabled Send.
        target = self.composer.tk_focusPrev() if event.state & 0x1 else self.composer.tk_focusNext()
        target.focus_set()
        return "break"

    def fit_transfer_columns(self, event):
        width = max(160, event.width-4)
        left = int(width*.48)
        self.transfer_view.column("file", width=left)
        self.transfer_view.column("state", width=width-left)

    def save_draft(self):
        pid = self.state.active
        if not pid:
            return
        # Flush Tk's modified flag before capturing a send generation. Its virtual
        # event may still be queued when Send is invoked in the same event turn.
        self.edited()
        old = self.state.draft(pid)
        text = self.composer.get("1.0", "end-1c")
        generation = old.generation + (text != old.text)
        self.state.drafts[pid] = Draft(text, self.composer.index("insert"), tuple(map(str, self.composer.tag_ranges("sel"))), self.composer.yview()[0], generation)

    def restore_draft(self):
        draft = self.state.draft(self.state.active) if self.state.active else Draft()
        self.composer.configure(state="normal")
        self.composer.delete("1.0", "end")
        self.composer.insert("1.0", draft.text)
        self.composer.mark_set("insert", draft.cursor)
        if draft.selection:
            self.composer.tag_add("sel", *draft.selection)
        self.composer.yview_moveto(draft.scroll)
        self.composer.edit_reset()
        self.composer.edit_modified(False)
        self.set_enabled()

    def set_enabled(self):
        enabled = bool(self.state.active) and not self.closing
        self.composer.configure(state="normal" if enabled else "disabled")
        self.attach_button.configure(state="normal" if enabled else "disabled")
        text = self.composer.get("1.0", "end-1c")
        self.send_button.configure(state="normal" if enabled and text.strip() and self.state.active not in self.pending else "disabled")

    def refresh_peers(self):
        if not self.app or not hasattr(self, "peers"):
            return
        query = self.search.get().casefold()
        ids = set(self.state.peers) | set(self.state.conversations) | set(self.state.drafts)
        visible = []
        for pid in sorted(ids, key=lambda p: self.state.peers.get(p, {}).get("name", p).casefold()):
            peer = self.state.peers.get(pid, {})
            name = peer.get("name", pid)
            if query not in (name+" "+pid).casefold():
                continue
            visible.append(pid)
            unread = self.state.conversations.get(pid, {}).get("unread", 0)
            text = f"{name}" + (f"   [{unread}]" if unread else "") + f"\n{peer.get('status', 'offline')} · {pid}"
            if self.peers.exists(pid):
                if self.peers.item(pid, "text") != text:
                    self.peers.item(pid, text=text)
            else:
                self.peers.insert("", "end", iid=pid, text=text)
        for pid in self.peers.get_children():
            if pid not in visible:
                self.peers.delete(pid)
        if self.state.active in visible:
            self.peers.selection_set(self.state.active)
        self.peer_empty.configure(text="" if visible else "Chưa tìm thấy người phù hợp.\nKiểm tra chế độ, mạng và cổng UDP.")

    def on_select(self, event=None):
        selected = self.peers.selection()
        if selected:
            self.select(selected[0])

    def select(self, pid):
        if pid == self.state.active or self.closing:
            return
        self.save_draft()
        if self.state.active:
            self.scrolls[self.state.active] = self.history.yview()[0]
        self.state.active = pid
        self.error.set("")
        self.typing.stop()
        self.restore_draft()
        self.update_header()
        self.history.show(self.state.conversations.get(pid, {}).get("messages", []), switching=True)
        if pid in self.scrolls:
            self.history.yview_moveto(self.scrolls[pid])
        def done(snapshot, error):
            if error:
                self.error.set(str(error))
            else:
                self.process_event(snapshot)
                if pid == self.state.active and snapshot.get("previous_unread", 0) > sum(not m.get("outgoing") for m in snapshot["messages"]):
                    self.error.set("Một phần tin cũ đã vượt giới hạn 500 tin trong bộ nhớ.")
        self.commands.submit(lambda: self.app.chat.select_peer(pid), done)

    def update_header(self, connection=None):
        pid = self.state.active
        peer = self.state.peers.get(pid, {})
        self.title.configure(text=peer.get("name", pid or "Không gian trò chuyện"))
        self.subtitle.configure(text=f"{peer.get('status', 'offline')} · {pid}" + (f" · {connection}" if connection else "") if pid else "Chọn một người ở danh sách bên trái")

    def enter(self, event):
        if event.state & 0x1:
            return None
        self.send()
        return "break"

    def send(self):
        pid = self.state.active
        if not pid or pid in self.pending or self.closing:
            return
        self.save_draft()
        draft = self.state.draft(pid)
        text, generation = draft.text, draft.generation
        if not text.strip():
            return
        self.pending.add(pid)
        self.set_enabled()
        def operation():
            self.app.chat.send_message(pid, text)
            warning = None
            if self.app.discovery.local_peer["status"] == "away":
                try:
                    self.app.discovery.set_status("online")
                except (OSError, RuntimeError) as exc:
                    warning = f"Tin đã được nhận để gửi; không đổi được online: {exc}"
            return warning
        def done(warning, error):
            self.pending.discard(pid)
            if error:
                self.error.set(str(error))
            else:
                # Snapshot current edits before testing acceptance. Never erase newer input.
                if self.state.active == pid:
                    self.save_draft()
                cleared = self.state.accepted(pid, generation, text)
                if cleared and self.state.active == pid:
                    self.restore_draft()
                if warning:
                    self.error.set(warning)
            self.set_enabled()
        self.commands.submit(operation, done)

    def recover(self, text):
        if not self.state.active:
            return
        if self.composer.get("1.0", "end-1c"):
            self.error.set("Bản nháp chưa trống. Lưu nội dung trước khi khôi phục tin gửi lỗi.")
            return
        self.composer.insert("1.0", text)
        self.composer.focus_set()
        self.error.set("Đã khôi phục. Kiểm tra với người nhận trước khi bấm Gửi lại để tránh trùng tin.")

    def recover_last(self):
        for message in reversed(self.state.conversations.get(self.state.active, {}).get("messages", [])):
            if message.get("state") == "failed":
                self.recover(message["text"])
                return
        self.error.set("Cuộc trò chuyện này không có tin gửi lỗi.")

    def new_messages(self, count):
        if count:
            self.new_button.configure(text=f"{count} tin nhắn mới ↓")
            self.new_button.grid(row=2, column=0, pady=4)
        else:
            self.new_button.grid_remove()

    def process_event(self, event):
        kind = event["type"]
        if kind == "conversation":
            if not self.state.conversation(event):
                return
            if event["peer_id"] == self.state.active:
                self.history.show(event["messages"])
            self.refresh_peers()
        elif kind == "peer_upsert":
            peer = event["peer"]
            old = self.state.peers.get(peer["peer_id"], {})
            self.state.peers[peer["peer_id"]] = peer
            if any(old.get(k) != peer.get(k) for k in ("name", "status")):
                self.refresh_peers()
                if peer["peer_id"] == self.state.active:
                    self.update_header()
        elif kind == "peer_removed":
            pid = event["peer_id"]
            if pid in self.state.peers:
                self.state.peers[pid] = {**self.state.peers[pid], "status": "offline"}
            self.refresh_peers()
            if pid == self.state.active:
                self.update_header()
        elif kind == "status_changed":
            self.status.set(event["status"])
        elif kind == "operation_failed":
            self.error.set(event["error"])
        elif kind in ("connection_opened", "connection_closed"):
            if event["peer_id"] == self.state.active:
                self.update_header("TCP kết nối" if kind == "connection_opened" else "TCP đã đóng · gửi để kết nối lại")
        elif kind.startswith("transfer_"):
            self.state.transfers[event["transfer_id"]] = event
            self.render_transfer(event)
        elif kind == "debug":
            # Debug is opt-in, bounded to the last event in the help view.
            self.last_debug = f"{event.get('timestamp', '')} {event['message']}"

    def change_status(self, event=None):
        requested = self.status.get()
        self.commands.submit(lambda: self.app.discovery.set_status(requested), self.status_done)

    def status_done(self, result, error):
        if error:
            self.status.set(self.app.discovery.local_peer["status"])
            self.error.set(str(error))

    def attach(self):
        pid = self.state.active
        if not pid or self.closing:
            return
        path = filedialog.askopenfilename(parent=self.root, title="Chọn file gửi")
        if path:
            self.send_file(pid, path)

    def send_file(self, pid, path):
        self.commands.submit(lambda: self.app.files.send_file(self.app.resolve_peer(pid), path), self.action_done)

    def action_done(self, result, error):
        if error:
            self.error.set(str(error))

    def render_transfer(self, event):
        tid = event["transfer_id"]
        phase = event["type"].removeprefix("transfer_")
        if phase in ("started", "progress"):
            phase = event.get("stage", "transferring")
        labels = dict(preparing="Chuẩn bị", transferring="Đang truyền", awaiting_confirmation="Chờ FILE_OK", completed="Hoàn tất", failed="Lỗi", cancelled="Đã hủy")
        def size(value):
            for unit in ("B", "KiB", "MiB", "GiB"):
                if value < 1024 or unit == "GiB":
                    return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
                value /= 1024
        detail = (f"{labels.get(phase, phase)} · {event['percent']:.0f}%\n"
                  f"{size(event['bytes_done'])} / {size(event['total_bytes'])}")
        peer = self.state.peers.get(event["peer_id"], {}).get("name", event["peer_id"])
        direction = "↑ Gửi" if event["direction"] == "send" else "↓ Nhận"
        values = (f"{direction} · {event['filename']}\n{peer}", detail)
        if self.transfer_view.exists(tid):
            self.transfer_view.item(tid, values=values)
        else:
            self.transfer_view.insert("", 0, iid=tid, values=values)
        self.transfer_button.configure(text=f"▾ File đã chia sẻ ({len(self.state.transfers)})" if self.transfer_panel.winfo_manager() else f"▸ File đã chia sẻ ({len(self.state.transfers)})")
        if event.get("error") or event.get("warning"):
            self.error.set(f"{event['filename']}: {event.get('error') or event.get('warning')}")
        self.update_cancel()

    def toggle_transfers(self):
        if self.transfer_panel.winfo_manager():
            self.transfer_panel.grid_remove()
        else:
            self.transfer_panel.grid(row=5, column=0, sticky="ew")
        self.transfer_button.configure(text=f"{'▾' if self.transfer_panel.winfo_manager() else '▸'} File đã chia sẻ ({len(self.state.transfers)})")

    def update_cancel(self, event=None):
        selected = self.transfer_view.selection()
        transfer = self.state.transfers.get(selected[0], {}) if selected else {}
        enabled = transfer.get("type") in ("transfer_started", "transfer_progress")
        self.cancel_button.configure(state="normal" if enabled else "disabled")

    def cancel_transfer(self):
        selection = self.transfer_view.selection()
        if selection:
            tid = selection[0]
            def done(cancelled, error):
                self.error.set(str(error) if error else "Đang hủy lượt truyền…" if cancelled else "Lượt truyền đã kết thúc hoặc file đã được lưu.")
            self.commands.submit(lambda: self.app.files.cancel_transfer(tid), done)

    def transfer_details(self, event=None):
        selection = self.transfer_view.selection()
        if not selection:
            return
        transfer = self.state.transfers[selection[0]]
        window = tk.Toplevel(self.root)
        window.title("Chi tiết file")
        box = self.frame(window, padx=24, pady=24)
        box.pack(fill="both", expand=True)
        labels = {"filename": "Tên file", "peer_id": "Người gửi/nhận", "bytes_done": "Byte đã truyền",
                  "total_bytes": "Tổng byte", "percent": "Phần trăm", "path": "Đã lưu tại", "saved_as": "Tên file bên nhận",
                  "sha256": "SHA-256", "error": "Lỗi", "warning": "Lưu ý"}
        text = "\n".join(f"{label}: {transfer[key]}" for key, label in labels.items() if key in transfer)
        self.label(box, text, wraplength=600, justify="left").pack(fill="both")
        self.button(box, "Đóng", window.destroy).pack(anchor="e", pady=12)

    def open_downloads(self):
        def operation():
            path = self.app.files.downloads_dir
            path.mkdir(parents=True, exist_ok=True)
            os.startfile(str(path))
        self.commands.submit(operation, self.action_done)

    def copy_endpoint(self):
        if self.state.active:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.state.active)

    def leave(self):
        pid = self.state.active
        if not pid or self.closing:
            return
        self.save_draft()
        self.state.active = None
        self.typing.stop()
        self.restore_draft()
        self.history.show([], switching=True)
        self.update_header()
        self.peers.selection_remove(*self.peers.selection())
        self.commands.submit(lambda: self.app.chat.leave_chat(pid), self.action_done)

    def help(self):
        window = tk.Toplevel(self.root)
        window.title("Cấu hình & trợ giúp")
        window.geometry("660x460")
        window.configure(bg=THEMES[self.theme]["surface"])
        box = self.frame(window, padx=24, pady=24)
        box.pack(fill="both", expand=True)
        self.label(box, "Kết nối trực tiếp, trong cùng mạng", font=("Cambria", 17, "bold")).pack(anchor="w")
        details = "Enter: gửi · Shift+Enter: xuống dòng\nCtrl+L: tìm người · Ctrl+O: gửi file · F1: trợ giúp\nCtrl+R: khôi phục tin lỗi gần nhất vào bản nháp trống\n\nĐã gửi = ghi thành công vào TCP, chưa phải đã đọc.\nTyping từ xa chưa được Protocol v1 hỗ trợ an toàn.\nLịch sử và bản nháp chỉ lưu trong RAM."
        if self.app:
            details += f"\n\n{self.app.local_peer['name']} · {self.settings.mode}\nTCP: {self.app.local_peer['peer_id']} · UDP: {self.app.discovery.udp_port}\nDownloads: {self.app.files.downloads_dir}\nFile rate: {self.settings.rate} byte/s\nĐể đổi cấu hình mạng, đóng và mở lại ứng dụng."
        details += "\n" + getattr(self, "last_debug", "")
        self.label(box, details, justify="left", wraplength=600, fg="muted").pack(anchor="w", pady=16)
        ttk.Checkbutton(box, text="Giảm chuyển động", variable=self.motion, command=self.save_preferences).pack(anchor="w")
        self.button(box, "Đóng", window.destroy).pack(anchor="e", pady=12)

    def poll(self):
        for _ in range(100):
            try:
                callback, result, error = self.commands.results.get_nowait()
            except queue.Empty:
                break
            callback(result, error)
            if self.finished:
                return
        if self.app and hasattr(self, "composer") and not self.closing:
            for _ in range(150):
                try:
                    event = self.app.events.get_nowait()
                except queue.Empty:
                    break
                self.process_event(event)
        self.poll_job = self.root.after(40, self.poll)

    def close(self):
        if self.closing:
            return
        if self.app and self.app.files.active_transfer_ids:
            if not messagebox.askyesno("Đang truyền file", "Dừng các lượt truyền và thoát?\nChọn Không để tiếp tục truyền.", parent=self.root):
                return
        self.closing = True
        if self.starting:
            self.error.set("Đang chờ khởi động hoàn tất để dọn dẹp…")
        elif self.app:
            self.set_enabled()
            self.shutdown()
        else:
            self.finish()

    def shutdown(self):
        self.error.set("Đang đóng kết nối…")
        def done(result, error):
            if error:
                self.closing = False
                self.error.set(f"Chưa dừng hết dịch vụ; hãy thử đóng lại: {error}")
            else:
                self.finish()
        self.commands.submit(self.app.shutdown, done)

    def finish(self):
        self.finished = True
        if hasattr(self, "typing"):
            self.typing.stop()
        self.commands.stop()
        self.root.after_cancel(self.poll_job)
        self.root.destroy()


def main():
    root = tk.Tk()
    Messenger(root)
    root.mainloop()
