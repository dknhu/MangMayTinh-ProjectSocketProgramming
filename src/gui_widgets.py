"""Small native Tk components; no image assets or third-party UI dependency."""
import tkinter as tk
from tkinter import font

THEMES = {
    "light": dict(bg="#F7F8FC", surface="#FFFFFF", elevated="#F0F1FA", text="#17213D",
                  muted="#596279", accent="#5046E5", violet="#8174F5", pink="#D47CBF",
                  peach="#F4A18A", incoming="#ECECFF", outgoing="#5046C8", border="#E4E7F0",
                  danger="#A32945", on_accent="#FFFFFF", selected="#E4E1FF"),
    "dark": dict(bg="#14182B", surface="#1D2338", elevated="#252C44", text="#F1F3FF",
                 muted="#B5BED5", accent="#A79CFF", violet="#8174F5", pink="#D47CBF",
                 peach="#F4A18A", incoming="#303750", outgoing="#6558DF", border="#39415A",
                 danger="#FFA6BA", on_accent="#FFFFFF", selected="#383653"),
}


class Ombre(tk.Canvas):
    """A four-pixel accent, repainted only on resize."""
    def __init__(self, master):
        super().__init__(master, height=4, highlightthickness=0)
        self.bind("<Configure>", self.draw)

    def draw(self, event=None):
        self.delete("all")
        stops = ("5046E5", "8174F5", "D47CBF", "F4A18A")
        colors = [tuple(int(c[i:i+2], 16) for i in (0, 2, 4)) for c in stops]
        width = max(1, self.winfo_width())
        for x in range(0, width, 3):
            value = x / width * 3
            left = min(2, int(value))
            ratio = value-left
            rgb = tuple(round(a+(b-a)*ratio) for a,b in zip(colors[left], colors[left+1]))
            self.create_rectangle(x, 0, x+3, 4, fill="#%02x%02x%02x" % rgb, outline="")


class History(tk.Canvas):
    """Draw only on conversation/size/theme change; no composer access."""
    def __init__(self, master, recover, changed, **kwargs):
        super().__init__(master, highlightthickness=1, takefocus=True, **kwargs)
        self.messages = []
        self.theme = THEMES["light"]
        self.recover = recover
        self.changed = changed
        self.positions = []
        self.new_count = 0
        self.body_font = font.Font(family="Segoe UI", size=11)
        self.small_font = font.Font(family="Segoe UI", size=10)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<MouseWheel>", self.wheel)
        self.bind("<Prior>", lambda e: self.yview_scroll(-1, "pages"))
        self.bind("<Next>", lambda e: self.yview_scroll(1, "pages"))

    def wheel(self, event):
        self.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def bottom(self):
        self.yview_moveto(1)
        self.new_count = 0
        self.changed(0)

    def anchor(self):
        top = self.canvasy(0)
        for mid, y, height in self.positions:
            if y + height >= top:
                return mid, top - y
        return None

    def show(self, messages, switching=False):
        if messages == self.messages and not switching:
            return
        previous = {m["id"] for m in self.messages}
        at_bottom = self.yview()[1] >= .985
        anchor = None if switching or at_bottom else self.anchor()
        fresh = sum(m["id"] not in previous for m in messages)
        self.messages = messages
        self.draw(anchor=anchor, bottom=switching or at_bottom)
        if switching or at_bottom:
            self.new_count = 0
        else:
            self.new_count += fresh
        self.changed(self.new_count)

    def draw(self, anchor=None, bottom=None):
        if bottom is None:
            bottom = self.yview()[1] >= .985
            anchor = None if bottom else self.anchor()
        t = self.theme
        self.configure(bg=t["bg"], highlightbackground=t["bg"], highlightcolor=t["accent"])
        self.delete("all")
        self.positions = []
        width = max(280, self.winfo_width())
        if not self.messages:
            x = width / 2
            self.create_oval(x-26, 70, x+26, 122, fill=t["incoming"], outline="")
            self.create_text(x, 95, text="···", font=("Segoe UI", 25), fill=t["accent"])
            self.create_text(x, 156, text="Một lời chào, một kết nối mới", font=("Segoe UI", 16, "bold"), fill=t["text"])
            self.create_text(x, 190, text="Chọn một người và bắt đầu trò chuyện.\nTin nhắn chỉ được giữ trong phiên này.",
                             font=self.small_font, fill=t["muted"], justify="center")
            self.configure(scrollregion=(0, 0, width, 250))
            return
        y = 24
        prior_out = None
        for message in self.messages:
            outgoing = message.get("outgoing", False)
            if prior_out is not None and outgoing != prior_out:
                y += 18
            max_width = min(540, int(width * .74))
            text = message["text"]
            natural = max((self.body_font.measure(line) for line in text.splitlines()), default=20)
            bubble_width = min(max_width, max(104, natural + 36))
            x = width - bubble_width - 28 if outgoing else 28
            item = self.create_text(x+18, y+16, anchor="nw", text=text, width=bubble_width-36,
                                    font=self.body_font, fill=t["on_accent"] if outgoing else t["text"])
            box = self.bbox(item)
            height = max(50, box[3]-box[1]+32)
            r = 18
            points = [x+r,y,x+bubble_width-r,y,x+bubble_width,y,x+bubble_width,y+r,
                      x+bubble_width,y+height-r,x+bubble_width,y+height,x+bubble_width-r,y+height,
                      x+r,y+height,x,y+height,x,y+height-r,x,y+r,x,y]
            shape = self.create_polygon(points, smooth=True, splinesteps=24,
                                        fill=t["outgoing"] if outgoing else t["incoming"], outline="")
            self.tag_lower(shape, item)
            if outgoing:
                # A small ribbon inside the bubble, never a gradient behind text.
                colors = (t["violet"], t["pink"], t["peach"])
                length = min(72, bubble_width-2*r)
                for i in range(24):
                    value = i / 23 * 2
                    left = min(1, int(value))
                    ratio = value-left
                    a, b = colors[left], colors[left+1]
                    rgb = tuple(round(int(a[j:j+2], 16)*(1-ratio)+int(b[j:j+2], 16)*ratio)
                                for j in (1, 3, 5))
                    self.create_line(x+r+i*length/24, y+6, x+r+(i+1)*length/24, y+6,
                                     fill="#%02x%02x%02x" % rgb, width=2)
            state = message.get("state", "sent")
            label = {"pending": "◷ Đang gửi", "sent": "✓ Đã gửi qua TCP", "failed": "! Gửi lỗi · Khôi phục bản nháp"}.get(state, state)
            extra = self.small_font.metrics("linespace") + 10 if outgoing else 6
            if outgoing:
                status = self.create_text(x+bubble_width, y+height+5, anchor="ne", text=label,
                                          font=self.small_font, fill=t["danger"] if state == "failed" else t["muted"])
                if state == "failed":
                    self.tag_bind(status, "<Button-1>", lambda e, value=text: self.recover(value))
            self.positions.append((message["id"], y, height+extra))
            y += height + extra + 10
            prior_out = outgoing
        self.configure(scrollregion=(0, 0, width, max(y+20, self.winfo_height())))
        if bottom:
            self.yview_moveto(1)
        elif anchor:
            position = next((p[1] for p in self.positions if p[0] == anchor[0]), self.positions[0][1])
            self.yview_moveto(max(0, position+anchor[1]) / max(y+20, self.winfo_height()))


class TypingDots(tk.Canvas):
    """Inactive until a verified remote signal is supplied by a future protocol adapter."""
    def __init__(self, master, **kwargs):
        super().__init__(master, height=24, highlightthickness=0, **kwargs)
        self.timer = None
        self.expiry = None
        self.phase = 0

    def stop(self):
        for job in (self.timer, self.expiry):
            if job:
                self.after_cancel(job)
        self.timer = self.expiry = None
        self.delete("all")

    def signal(self, name, theme, reduced_motion=False):
        self.stop()
        self.configure(bg=theme["surface"])
        def tick():
            self.delete("all")
            for i in range(3):
                offset = -2 if i == self.phase and not reduced_motion else 0
                self.create_oval(5+i*12, 10+offset, 11+i*12, 16+offset,
                                 fill=theme["accent"] if i == self.phase else theme["muted"], outline="")
            self.create_text(48, 13, anchor="w", text=f"{name} đang nhập…", fill=theme["muted"], font=("Segoe UI", 9))
            self.phase = (self.phase+1) % 3
            self.timer = None if reduced_motion else self.after(240, tick)
        tick()
        self.expiry = self.after(3000, self.stop)
