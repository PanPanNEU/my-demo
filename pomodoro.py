import tkinter as tk
from tkinter import ttk
import time
import threading
import math

# ---------- constants ----------
WORK_MIN = 25
SHORT_BREAK_MIN = 5
LONG_BREAK_MIN = 15
POMODOROS_PER_LONG_BREAK = 4

# colors
BG = "#1e1e2e"
SURFACE = "#2a2a3c"
TEXT = "#cdd6f4"
ACCENT = "#f38ba8"
ACCENT2 = "#a6e3a1"
ACCENT3 = "#89b4fa"
PROGRESS_BG = "#45475a"
BTN_BG = "#2a2a3c"
BTN_ACTIVE = "#45475a"
RING_COLOR = "#f38ba8"
RING_BG = "#45475a"


class PomodoroTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("Pomodoro Timer")
        self.root.geometry("360x480")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        # state
        self.mode = "pomodoro"  # pomodoro | short_break | long_break
        self.seconds_left = WORK_MIN * 60
        self.running = False
        self.paused = False
        self.pomodoro_count = 0
        self.always_on_top = tk.BooleanVar(value=True)
        self.root.attributes("-topmost", True)

        self._build_ui()
        self._update_display()

    # -------- UI construction --------
    def _build_ui(self):
        # -- top bar (always-on-top toggle) --
        top_bar = tk.Frame(self.root, bg=BG)
        top_bar.pack(fill="x", padx=16, pady=(12, 0))
        tk.Checkbutton(
            top_bar, text="置顶", variable=self.always_on_top,
            command=self._toggle_top, fg=TEXT, bg=BG,
            selectcolor=SURFACE, activebackground=BG,
            activeforeground=TEXT, font=("Microsoft YaHei", 9),
        ).pack(side="left")
        self.pomo_label = tk.Label(
            top_bar, text="", fg=ACCENT3, bg=BG,
            font=("Microsoft YaHei", 10, "bold"),
        )
        self.pomo_label.pack(side="right")

        # -- mode tabs --
        tab_frame = tk.Frame(self.root, bg=SURFACE)
        tab_frame.pack(pady=(16, 0), ipady=2)
        for name, text, color in [
            ("pomodoro", "专注", ACCENT),
            ("short_break", "短休", ACCENT2),
            ("long_break", "长休", ACCENT3),
        ]:
            btn = tk.Label(
                tab_frame, text=text, fg=TEXT, bg=SURFACE,
                font=("Microsoft YaHei", 11), padx=18, pady=4,
                cursor="hand2",
            )
            btn.pack(side="left", padx=2)
            btn.bind("<Button-1>", lambda e, m=name: self._switch_mode(m))
            setattr(self, f"tab_{name}", btn)

        # -- ring canvas --
        self.canvas_size = 240
        self.canvas = tk.Canvas(
            self.root, width=self.canvas_size, height=self.canvas_size,
            bg=BG, highlightthickness=0,
        )
        self.canvas.pack(pady=(16, 0))

        # -- timer text on canvas --
        self.timer_text = self.canvas.create_text(
            self.canvas_size // 2, self.canvas_size // 2,
            text="25:00", fill=TEXT,
            font=("Segoe UI", 44, "bold"),
        )

        # -- mode label below timer --
        self.mode_text = self.canvas.create_text(
            self.canvas_size // 2, self.canvas_size // 2 + 42,
            text="专注", fill=ACCENT,
            font=("Microsoft YaHei", 11),
        )

        # -- control buttons --
        ctrl_frame = tk.Frame(self.root, bg=BG)
        ctrl_frame.pack(pady=(14, 0))
        self.start_btn = tk.Button(
            ctrl_frame, text="▶  开始", command=self._start,
            font=("Microsoft YaHei", 11, "bold"),
            bg=ACCENT, fg=BG, activebackground="#e06c8a",
            activeforeground=BG, bd=0, padx=20, pady=6, cursor="hand2",
        )
        self.start_btn.pack(side="left", padx=3)
        self.pause_btn = tk.Button(
            ctrl_frame, text="⏸  暂停", command=self._pause,
            font=("Microsoft YaHei", 11, "bold"),
            bg=ACCENT3, fg=BG, activebackground="#74a8e3",
            activeforeground=BG, bd=0, padx=20, pady=6, cursor="hand2",
            state="disabled",
        )
        self.pause_btn.pack(side="left", padx=3)
        self.reset_btn = tk.Button(
            ctrl_frame, text="↺  重置", command=self._reset,
            font=("Microsoft YaHei", 11, "bold"),
            bg=PROGRESS_BG, fg=TEXT, activebackground="#545468",
            activeforeground=TEXT, bd=0, padx=20, pady=6, cursor="hand2",
        )
        self.reset_btn.pack(side="left", padx=3)

        # -- skip button --
        skip_frame = tk.Frame(self.root, bg=BG)
        skip_frame.pack(pady=(8, 0))
        tk.Button(
            skip_frame, text="跳过 →", command=self._skip,
            font=("Microsoft YaHei", 9),
            bg=BG, fg=ACCENT3, activebackground=SURFACE,
            activeforeground=ACCENT3, bd=0, padx=12, pady=2, cursor="hand2",
        ).pack()

        # -- progress bar --
        self.progress = ttk.Progressbar(
            self.root, length=300, mode="determinate",
            style="Pomodoro.Horizontal.TProgressbar",
        )
        self.progress.pack(pady=(12, 0))

        # -- style --
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(
            "Pomodoro.Horizontal.TProgressbar",
            troughcolor=PROGRESS_BG, background=ACCENT,
            darkcolor=ACCENT, lightcolor=ACCENT, bordercolor=BG,
            thickness=6,
        )

        self._update_tab_highlights()

    # -------- timer logic --------
    @property
    def _mode_duration(self):
        return {
            "pomodoro": WORK_MIN * 60,
            "short_break": SHORT_BREAK_MIN * 60,
            "long_break": LONG_BREAK_MIN * 60,
        }[self.mode]

    @property
    def _mode_label(self):
        return {
            "pomodoro": "专注",
            "short_break": "短休",
            "long_break": "长休",
        }[self.mode]

    @property
    def _mode_color(self):
        return {
            "pomodoro": ACCENT,
            "short_break": ACCENT2,
            "long_break": ACCENT3,
        }[self.mode]

    def _update_tab_highlights(self):
        for name in ("pomodoro", "short_break", "long_break"):
            tab = getattr(self, f"tab_{name}")
            if name == self.mode:
                tab.configure(fg=BG, bg=self._mode_color)
            else:
                tab.configure(fg=TEXT, bg=SURFACE)

    def _switch_mode(self, mode):
        if self.running:
            return  # block switching while running
        self.mode = mode
        self.seconds_left = self._mode_duration
        self._update_display()
        self._update_tab_highlights()

    def _start(self):
        if not self.running:
            self.running = True
            self.paused = False
            self.start_btn.configure(state="disabled")
            self.pause_btn.configure(state="normal", text="⏸  暂停")
            self._run_timer()

    def _pause(self):
        if not self.running:
            return
        if self.paused:
            self.paused = False
            self.pause_btn.configure(text="⏸  暂停")
            self._run_timer()
        else:
            self.paused = True
            self.pause_btn.configure(text="▶  继续")

    def _reset(self):
        self.running = False
        self.paused = False
        self.seconds_left = self._mode_duration
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="⏸  暂停")
        self._update_display()

    def _skip(self):
        was_running = self.running
        self.running = False
        self.paused = False
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="⏸  暂停")
        if self.mode == "pomodoro":
            self.pomodoro_count += 1
            self._advance_pomodoro()
        else:
            self.mode = "pomodoro"
            self.seconds_left = WORK_MIN * 60
            self._update_tab_highlights()
        self._update_display()
        if was_running:
            self._start()

    def _advance_pomodoro(self):
        if self.mode == "pomodoro":
            if self.pomodoro_count % POMODOROS_PER_LONG_BREAK == 0:
                self.mode = "long_break"
                self.seconds_left = LONG_BREAK_MIN * 60
            else:
                self.mode = "short_break"
                self.seconds_left = SHORT_BREAK_MIN * 60
        else:
            self.mode = "pomodoro"
            self.seconds_left = WORK_MIN * 60
        self._update_tab_highlights()

    def _run_timer(self):
        if not self.running or self.paused:
            return
        if self.seconds_left <= 0:
            self._on_timer_end()
            return
        self.seconds_left -= 1
        self._update_display()
        self.root.after(1000, self._run_timer)

    def _on_timer_end(self):
        self.running = False
        self.paused = False
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="⏸  暂停")
        self._flash_and_beep()
        if self.mode == "pomodoro":
            self.pomodoro_count += 1
        self._advance_pomodoro()
        self._update_display()

    def _flash_and_beep(self):
        def _flash():
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            for _ in range(4):
                self.root.configure(bg=ACCENT)
                self.root.update()
                time.sleep(0.15)
                self.root.configure(bg=BG)
                self.root.update()
                time.sleep(0.15)

        threading.Thread(target=_flash, daemon=True).start()

    # -------- display --------
    def _update_display(self):
        mins = self.seconds_left // 60
        secs = self.seconds_left % 60
        self.canvas.itemconfigure(
            self.timer_text, text=f"{mins:02d}:{secs:02d}"
        )
        self.canvas.itemconfigure(
            self.mode_text, text=self._mode_label, fill=self._mode_color
        )

        # ring
        total = self._mode_duration
        elapsed = total - self.seconds_left
        self._draw_ring(elapsed / total if total > 0 else 0)

        # progress bar
        self.progress.configure(
            maximum=total, value=elapsed,
            style="Pomodoro.Horizontal.TProgressbar",
        )
        s = ttk.Style()
        s.configure(
            "Pomodoro.Horizontal.TProgressbar",
            background=self._mode_color,
            troughcolor=PROGRESS_BG, bordercolor=BG, thickness=6,
        )

        # pomodoro counter
        self.pomo_label.configure(
            text="🍅 " * (self.pomodoro_count % POMODOROS_PER_LONG_BREAK)
        )

    def _draw_ring(self, fraction):
        self.canvas.delete("ring")
        cx = self.canvas_size // 2
        cy = self.canvas_size // 2
        r = 90
        width = 8

        # background ring
        self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            outline=RING_BG, width=width, tags="ring",
        )
        if fraction > 0:
            # arc coords same as oval
            # tkinter create_arc: start=0 is 3 o'clock, goes clockwise
            extent = -fraction * 360
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=extent,
                outline=self._mode_color, width=width,
                style="arc", tags="ring",
            )

    def _toggle_top(self):
        self.root.attributes("-topmost", self.always_on_top.get())


def main():
    root = tk.Tk()
    try:
        root.iconbitmap(default="")
    except Exception:
        pass
    PomodoroTimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
