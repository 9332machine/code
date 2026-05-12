"""
番茄钟 - 桌面 Pomodoro Technique 计时器
功能完整，界面美观，无需第三方依赖（仅使用 Python 标准库）
"""

import tkinter as tk
from tkinter import messagebox
import json
import os
import winsound


# ============================================================
#  配置
# ============================================================

APP_NAME = "🍅 番茄钟"
SETTINGS_FILE = "pomodoro_settings.json"

COLORS = {
    "primary": "#e74c3c",
    "primary_dark": "#c0392b",
    "primary_light": "#fadbd8",
    "bg": "#ffffff",
    "bg_dark": "#f8f9fa",
    "text": "#2c3e50",
    "text_light": "#95a5a6",
    "break_bg": "#2ecc71",
    "break_dark": "#27ae60",
    "break_light": "#d5f5e3",
}

DEFAULT_SETTINGS = {
    "work_duration": 25,
    "short_break": 5,
    "long_break": 15,
    "long_break_interval": 4,
    "auto_start_work": False,
    "auto_start_break": False,
    "always_on_top": False,
    "sound_enabled": True,
}

MODE_META = {
    "work": {
        "label": "🎯 专注工作",
        "color": COLORS["primary"],
        "dark": COLORS["primary_dark"],
        "light": COLORS["primary_light"],
        "sound_freq": 800,
    },
    "short_break": {
        "label": "☕ 短暂休息",
        "color": COLORS["break_bg"],
        "dark": COLORS["break_dark"],
        "light": COLORS["break_light"],
        "sound_freq": 600,
    },
    "long_break": {
        "label": "🌟 长休息",
        "color": "#3498db",
        "dark": "#2980b9",
        "light": "#d6eaf8",
        "sound_freq": 500,
    },
}


# ============================================================
#  通知系统
# ============================================================

class Notifier:
    """跨平台通知（Windows 优先使用原生 toast）"""

    @staticmethod
    def notify(title, message):
        """弹出通知"""
        try:
            from plyer import notification
            notification.notify(title=title, message=message, timeout=5)
            return
        except Exception:
            pass
        try:
            from win10toast import ToastNotifier
            ToastNotifier().show_toast(title, message, duration=5)
            return
        except Exception:
            pass
        # 纯 fallback：控制台（处理 GBK 编码问题）
        safe_title = title.encode("utf-8", errors="replace").decode("utf-8")
        safe_msg = message.encode("utf-8", errors="replace").decode("utf-8")
        try:
            print(f"\a[{safe_title}] {safe_msg}")
        except Exception:
            pass  # 如果控制台也不支持，安静忽略

    @staticmethod
    def beep(freq=800, duration=300):
        """系统蜂鸣"""
        try:
            winsound.Beep(freq, duration)
        except Exception:
            winsound.MessageBeep(winsound.MB_OK)


# ============================================================
#  设置管理
# ============================================================

class Settings:
    def __init__(self):
        self.data = dict(DEFAULT_SETTINGS)
        self._load()

    def _load(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    self.data.update(json.load(f))
            except Exception:
                pass

    def save(self):
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()

    def get_duration(self, mode):
        if mode == "work":
            return self["work_duration"] * 60
        elif mode == "short_break":
            return self["short_break"] * 60
        elif mode == "long_break":
            return self["long_break"] * 60
        return 0


# ============================================================
#  主应用
# ============================================================

class PomodoroApp:
    def __init__(self):
        self.settings = Settings()

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("440x580")
        self.root.configure(bg=COLORS["bg"])
        self.root.resizable(False, False)
        self.center_window()

        # 状态
        self.state = "idle"          # idle | work | short_break | long_break | paused
        self.pomodoro_count = 0
        self.session_count = 0       # 当前周期内的专注次数
        self.time_left = 0
        self.total_time = 0
        self._after_id = None

        self.setup_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.attributes("-topmost", self.settings["always_on_top"])

        # 快捷键
        self.root.bind("<space>", lambda e: self.toggle_start_pause())
        self.root.bind("<Escape>", lambda e: self.reset_timer())

        self._update_display()

    # --------------- 窗口 ---------------

    def center_window(self):
        w, h = 440, 580
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    # --------------- UI ---------------

    def setup_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = tk.Frame(self.root, bg=COLORS["bg"], padx=30, pady=20)
        main.grid(sticky="nsew")
        main.columnconfigure(0, weight=1)

        # --- 标题栏 ---
        title_frame = tk.Frame(main, bg=COLORS["bg"])
        title_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        title_frame.columnconfigure(0, weight=1)

        tk.Label(
            title_frame,
            text=APP_NAME,
            font=("Segoe UI", 14, "bold"),
            fg=COLORS["text"],
            bg=COLORS["bg"],
        ).grid(row=0, column=0, sticky="w")

        settings_btn = tk.Button(
            title_frame,
            text="⚙",
            font=("Segoe UI", 18),
            bd=0,
            bg=COLORS["bg"],
            fg=COLORS["text_light"],
            activebackground=COLORS["bg"],
            activeforeground=COLORS["text"],
            cursor="hand2",
            command=self.open_settings,
        )
        settings_btn.grid(row=0, column=1, sticky="e")

        # --- 模式指示 ---
        self.mode_frame = tk.Frame(main, bg=COLORS["primary"], height=42)
        self.mode_frame.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        self.mode_frame.grid_propagate(False)
        self.mode_frame.columnconfigure(0, weight=1)

        self.mode_label = tk.Label(
            self.mode_frame,
            text="准备开始",
            font=("Segoe UI", 12, "bold"),
            fg="white",
            bg=COLORS["primary"],
        )
        self.mode_label.grid(row=0, column=0, sticky="ns")

        # --- 计时器 ---
        timer_frame = tk.Frame(main, bg=COLORS["bg"])
        timer_frame.grid(row=2, column=0, pady=(0, 10))
        self.timer_label = tk.Label(
            timer_frame,
            text="25:00",
            font=("Segoe UI", 80, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["bg"],
        )
        self.timer_label.pack()

        # --- 进度条 ---
        progress_outer = tk.Frame(main, bg=COLORS["bg_dark"], height=8)
        progress_outer.grid(row=3, column=0, sticky="ew", pady=(0, 25))
        progress_outer.grid_propagate(False)
        self.progress_fill = tk.Frame(
            progress_outer, bg=COLORS["primary"], height=8, width=0
        )
        self.progress_fill.pack(side=tk.LEFT, fill=tk.BOTH)

        # --- 控制按钮 ---
        ctrl = tk.Frame(main, bg=COLORS["bg"])
        ctrl.grid(row=4, column=0, pady=(0, 20))

        self.start_btn = self._mkbtn(
            ctrl, "▶  开始", 12, self.toggle_start_pause,
            COLORS["primary"], "white", COLORS["primary_dark"],
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.skip_btn = self._mkbtn(
            ctrl, "⏭  跳过", 8, self.skip_phase,
            COLORS["bg_dark"], COLORS["text"], "#e9ecef",
        )
        self.skip_btn.pack(side=tk.LEFT, padx=5)

        self.reset_btn = self._mkbtn(
            ctrl, "↺  重置", 8, self.reset_timer,
            COLORS["bg_dark"], COLORS["text"], "#e9ecef",
        )
        self.reset_btn.pack(side=tk.LEFT, padx=5)

        # --- 统计 ---
        stats_frame = tk.Frame(main, bg=COLORS["bg"], cursor="hand2")
        stats_frame.grid(row=5, column=0, pady=(0, 10))
        stats_frame.bind("<Button-1>", lambda e: self._reset_count())

        self.stats_label = tk.Label(
            stats_frame,
            text="🍅  已完成 0 个番茄",
            font=("Segoe UI", 12),
            fg=COLORS["text_light"],
            bg=COLORS["bg"],
        )
        self.stats_label.pack()

        hint = tk.Label(
            stats_frame,
            text="（点击重置计数）",
            font=("Segoe UI", 9),
            fg=COLORS["text_light"],
            bg=COLORS["bg"],
        )
        hint.pack()

        # --- 状态栏 ---
        tk.Label(
            main,
            text="空格 开始/暂停  |  ESC 重置",
            font=("Segoe UI", 9),
            fg=COLORS["text_light"],
            bg=COLORS["bg"],
        ).grid(row=6, column=0, sticky="s", pady=(10, 0))

    def _mkbtn(self, parent, text, width, cmd, bg, fg, activebg):
        btn = tk.Button(
            parent,
            text=text,
            font=("Segoe UI", 11, "bold"),
            width=width,
            height=1,
            bd=0,
            cursor="hand2",
            command=cmd,
            bg=bg,
            fg=fg,
            activebackground=activebg,
            activeforeground=fg,
        )
        btn.bind("<Enter>", lambda e, b=btn, c=activebg: b.configure(bg=c))
        btn.bind("<Leave>", lambda e, b=btn, c=bg: b.configure(bg=c))
        return btn

    # --------------- 界面更新 ---------------

    def _set_mode_theme(self, mode):
        """切换主题色"""
        if mode == "idle" or mode == "paused" or mode is None:
            return

        meta = MODE_META.get(mode, MODE_META["work"])
        self.mode_frame.configure(bg=meta["color"])
        self.mode_label.configure(bg=meta["color"], text=meta["label"])
        self.timer_label.configure(fg=meta["color"])
        self.progress_fill.configure(bg=meta["color"])

    def _update_display(self):
        """刷新计时器显示"""
        if self.state == "idle":
            mins = self.settings["work_duration"]
            secs = 0
        else:
            mins = self.time_left // 60
            secs = self.time_left % 60

        self.timer_label.configure(text=f"{mins:02d}:{secs:02d}")
        self._update_progress()

        # 窗口标题
        if self.state == "work":
            self.root.title(f"{mins:02d}:{secs:02d} - 工作中 - {APP_NAME}")
        elif self.state in ("short_break", "long_break"):
            self.root.title(f"{mins:02d}:{secs:02d} - 休息中 - {APP_NAME}")
        else:
            self.root.title(APP_NAME)

    def _update_progress(self):
        if self.state == "idle" or self.total_time == 0:
            w = 0
        else:
            pct = max(0, self.time_left / self.total_time)
            w = int(pct * 370)  # progress bar width ≈ 370
        self.progress_fill.configure(width=w)

    def _update_stats(self):
        self.stats_label.configure(
            text=f"🍅  已完成 {self.pomodoro_count} 个番茄"
        )

    def _flash_taskbar(self):
        """闪烁任务栏图标"""
        self.root.attributes("-topmost", True)
        self.root.attributes("-topmost", self.settings["always_on_top"])

    # --------------- 计时核心 ---------------

    def _get_target_duration(self):
        if self.state == "work":
            return self.settings["work_duration"] * 60
        elif self.state == "short_break":
            return self.settings["short_break"] * 60
        elif self.state == "long_break":
            return self.settings["long_break"] * 60
        return 0

    def _start_countdown(self):
        """启动倒计时循环"""
        if self._after_id:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self._tick()

    def _tick(self):
        if self.state == "paused":
            return

        self.time_left -= 1
        self._update_display()

        if self.time_left <= 0:
            self._on_timer_complete()
            return

        self._after_id = self.root.after(1000, self._tick)

    def _on_timer_complete(self):
        """计时结束"""
        old_state = self.state

        if old_state == "work":
            self.pomodoro_count += 1
            self.session_count += 1
            self._update_stats()

            # 决定长休息
            if self.session_count >= self.settings["long_break_interval"]:
                next_mode = "long_break"
                self.session_count = 0
            else:
                next_mode = "short_break"

            Notifier.notify(
                "🍅 番茄钟完成！",
                f"已完成 {self.pomodoro_count} 个番茄，该休息一下了！",
            )
            if self.settings["sound_enabled"]:
                Notifier.beep(800, 400)
                self.root.after(500, lambda: Notifier.beep(1000, 400))

            if self.settings["auto_start_break"]:
                self._enter_mode_and_start(next_mode)
            else:
                self._enter_mode(next_mode)

        else:  # 休息结束
            Notifier.notify(
                "☕ 休息结束！",
                "准备开始下一个番茄钟吧！",
            )
            if self.settings["sound_enabled"]:
                Notifier.beep(600, 500)

            if self.settings["auto_start_work"]:
                self._enter_mode_and_start("work")
            else:
                self._enter_mode("work")

        self._flash_taskbar()

    def _enter_mode(self, mode):
        """进入某个模式（不自动开始）"""
        self.state = mode
        self.time_left = self.settings.get_duration(mode)
        self.total_time = self.time_left
        self._set_mode_theme(mode)
        self._update_display()
        self.start_btn.configure(text="▶  开始")

    def _enter_mode_and_start(self, mode):
        """进入某个模式并开始计时"""
        self._enter_mode(mode)
        self._start_countdown()
        self.start_btn.configure(text="⏸  暂停")

    # --------------- 公开操作 ---------------

    def toggle_start_pause(self):
        """开始 / 暂停"""
        if self.state == "idle":
            self._enter_mode_and_start("work")

        elif self.state == "paused":
            self.state = self._paused_state
            self._start_countdown()
            self.start_btn.configure(text="⏸  暂停")

        elif self._after_id is not None:
            # 正在运行 → 暂停
            self._paused_state = self.state
            self.state = "paused"
            if self._after_id:
                self.root.after_cancel(self._after_id)
                self._after_id = None
            self.start_btn.configure(text="▶  继续")

        else:
            # 已进入某个模式但未开始 → 开始
            self._paused_state = self.state
            self._start_countdown()
            self.start_btn.configure(text="⏸  暂停")

    def skip_phase(self):
        """跳转到下一阶段"""
        if self.state in ("work", "short_break", "long_break", "paused"):
            if self._after_id:
                self.root.after_cancel(self._after_id)
                self._after_id = None
            # 如果跳过时处于暂停状态，先恢复真实状态
            if self.state == "paused":
                self.state = self._paused_state
            self.time_left = 0
            self._on_timer_complete()

    def reset_timer(self):
        """重置到初始状态"""
        if self._after_id:
            self.root.after_cancel(self._after_id)
            self._after_id = None

        self.state = "idle"
        self.time_left = 0
        self.total_time = 0

        self._set_mode_theme(None)
        self.mode_frame.configure(bg=COLORS["primary"])
        self.mode_label.configure(bg=COLORS["primary"], text="准备开始")
        self.timer_label.configure(fg=COLORS["primary"])
        self.progress_fill.configure(bg=COLORS["primary"], width=0)
        self.start_btn.configure(text="▶  开始")
        self._update_display()

    def _reset_count(self):
        """重置番茄计数"""
        self.pomodoro_count = 0
        self.session_count = 0
        self._update_stats()

    # --------------- 设置窗口 ---------------

    def open_settings(self):
        if hasattr(self, "_settings_win") and self._settings_win.winfo_exists():
            self._settings_win.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("设置")
        win.geometry("380x420")
        win.configure(bg=COLORS["bg"])
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        self._settings_win = win

        # 将窗口居中于主窗口
        x = self.root.winfo_x() + (self.root.winfo_width() - 380) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 420) // 2
        win.geometry(f"+{x}+{y}")

        frame = tk.Frame(win, bg=COLORS["bg"], padx=25, pady=20)
        frame.pack(fill=tk.BOTH, expand=True)

        row = 0

        def add_spin(label, key, from_, to, unit="分钟"):
            nonlocal row
            tk.Label(
                frame, text=label, font=("Segoe UI", 10),
                fg=COLORS["text"], bg=COLORS["bg"], anchor="w",
            ).grid(row=row, column=0, sticky="w", pady=(8, 2))
            var = tk.IntVar(value=self.settings[key])
            spin = tk.Spinbox(
                frame, from_=from_, to=to, textvariable=var,
                width=6, font=("Segoe UI", 10),
                state="readonly",
            )
            spin.grid(row=row, column=1, sticky="e")
            tk.Label(
                frame, text=unit, font=("Segoe UI", 10),
                fg=COLORS["text_light"], bg=COLORS["bg"],
            ).grid(row=row, column=2, sticky="w", padx=(5, 0))
            row += 1
            return var

        def add_check(label, key):
            nonlocal row
            var = tk.BooleanVar(value=self.settings[key])
            cb = tk.Checkbutton(
                frame, text=label, variable=var,
                font=("Segoe UI", 10),
                bg=COLORS["bg"], fg=COLORS["text"],
                activebackground=COLORS["bg"],
                selectcolor=COLORS["bg"],
            )
            cb.grid(row=row, column=0, columnspan=3, sticky="w", pady=4)
            row += 1
            return var

        work_var = add_spin("专注时长", "work_duration", 1, 120)
        short_var = add_spin("短休息", "short_break", 1, 60)
        long_var = add_spin("长休息", "long_break", 1, 120)
        interval_var = add_spin("长休息间隔（番茄数）", "long_break_interval", 1, 20)
        auto_work_var = add_check("休息结束后自动开始专注", "auto_start_work")
        auto_break_var = add_check("专注结束后自动开始休息", "auto_start_break")
        top_var = add_check("窗口置顶", "always_on_top")
        sound_var = add_check("启用声音提醒", "sound_enabled")

        def save_settings():
            self.settings["work_duration"] = work_var.get()
            self.settings["short_break"] = short_var.get()
            self.settings["long_break"] = long_var.get()
            self.settings["long_break_interval"] = interval_var.get()
            self.settings["auto_start_work"] = auto_work_var.get()
            self.settings["auto_start_break"] = auto_break_var.get()
            self.settings["always_on_top"] = top_var.get()
            self.settings["sound_enabled"] = sound_var.get()
            self.root.attributes("-topmost", self.settings["always_on_top"])
            # 空闲时刷新显示
            if self.state == "idle":
                self._update_display()
            win.destroy()

        tk.Button(
            frame,
            text="保存",
            font=("Segoe UI", 11, "bold"),
            bg=COLORS["primary"],
            fg="white",
            bd=0,
            cursor="hand2",
            activebackground=COLORS["primary_dark"],
            activeforeground="white",
            command=save_settings,
        ).grid(row=row, column=0, columnspan=3, pady=(20, 0))

    # --------------- 关闭 ---------------

    def on_close(self):
        if self.state in ("work", "short_break", "long_break"):
            if not messagebox.askokcancel(
                "关闭确认",
                "计时器正在运行，确定要退出吗？",
                icon="warning",
            ):
                return
        self.settings.save()
        self.root.destroy()

    # --------------- 启动 ---------------

    def run(self):
        self.root.mainloop()


# ============================================================
#  入口
# ============================================================

if __name__ == "__main__":
    app = PomodoroApp()
    app.run()
