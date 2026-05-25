import ctypes
import ctypes.wintypes
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk


user32 = ctypes.windll.user32

user32.GetForegroundWindow.argtypes = ()
user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
user32.GetWindowTextLengthW.argtypes = (ctypes.wintypes.HWND,)
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = (ctypes.wintypes.HWND, ctypes.wintypes.LPWSTR, ctypes.c_int)
user32.GetWindowTextW.restype = ctypes.c_int
user32.IsWindow.argtypes = (ctypes.wintypes.HWND,)
user32.IsWindow.restype = ctypes.wintypes.BOOL
user32.IsWindowVisible.argtypes = (ctypes.wintypes.HWND,)
user32.IsWindowVisible.restype = ctypes.wintypes.BOOL
user32.SetForegroundWindow.argtypes = (ctypes.wintypes.HWND,)
user32.SetForegroundWindow.restype = ctypes.wintypes.BOOL
user32.ShowWindow.argtypes = (ctypes.wintypes.HWND, ctypes.c_int)
user32.ShowWindow.restype = ctypes.wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = (ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
user32.AttachThreadInput.argtypes = (ctypes.wintypes.DWORD, ctypes.wintypes.DWORD, ctypes.wintypes.BOOL)
user32.AttachThreadInput.restype = ctypes.wintypes.BOOL
user32.BringWindowToTop.argtypes = (ctypes.wintypes.HWND,)
user32.BringWindowToTop.restype = ctypes.wintypes.BOOL
user32.SetFocus.argtypes = (ctypes.wintypes.HWND,)
user32.SetFocus.restype = ctypes.wintypes.HWND
kernel32 = ctypes.windll.kernel32
kernel32.GetCurrentThreadId.argtypes = ()
kernel32.GetCurrentThreadId.restype = ctypes.wintypes.DWORD

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
VK_SPACE = 0x20
VK_F5 = 0x74
VK_F6 = 0x75
VK_F8 = 0x77
SC_SPACE = 0x39
SW_RESTORE = 9


EnumWindowsProc = ctypes.WINFUNCTYPE(
    ctypes.wintypes.BOOL,
    ctypes.wintypes.HWND,
    ctypes.wintypes.LPARAM,
)

user32.EnumWindows.argtypes = (EnumWindowsProc, ctypes.wintypes.LPARAM)
user32.EnumWindows.restype = ctypes.wintypes.BOOL


def list_visible_windows():
    windows = []

    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        if title:
            windows.append((hwnd, title))
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return windows


def focus_window(hwnd):
    if not hwnd or not user32.IsWindow(hwnd):
        return False

    current_thread_id = kernel32.GetCurrentThreadId()
    target_thread_id = user32.GetWindowThreadProcessId(hwnd, None)
    attached = False

    user32.ShowWindow(hwnd, SW_RESTORE)
    if target_thread_id:
        attached = bool(user32.AttachThreadInput(current_thread_id, target_thread_id, True))

    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.SetFocus(hwnd)
    time.sleep(0.05)
    focused = user32.GetForegroundWindow() == hwnd

    if attached:
        user32.AttachThreadInput(current_thread_id, target_thread_id, False)

    return focused


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", ctypes.wintypes.WORD),
        ("wScan", ctypes.wintypes.WORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.wintypes.ULONG)),
    )


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", ctypes.wintypes.LONG),
        ("dy", ctypes.wintypes.LONG),
        ("mouseData", ctypes.wintypes.DWORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.wintypes.ULONG)),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", ctypes.wintypes.DWORD),
        ("wParamL", ctypes.wintypes.WORD),
        ("wParamH", ctypes.wintypes.WORD),
    )


class INPUT_UNION(ctypes.Union):
    _fields_ = (
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT),
    )


class INPUT(ctypes.Structure):
    _fields_ = (
        ("type", ctypes.wintypes.DWORD),
        ("union", INPUT_UNION),
    )


user32.SendInput.argtypes = (ctypes.wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = ctypes.wintypes.UINT


class AutoClicker:
    def __init__(self, on_status):
        self.on_status = on_status
        self.clicking = threading.Event()
        self.worker_thread = None
        self.lock = threading.Lock()

        self.click_button = "left"
        self.interval_seconds = 0.1
        self.start_delay_seconds = 0.0
        self.limit_enabled = False
        self.max_clicks = 100
        self.click_count = 0
        self.target_hwnd = None

    def configure(self, click_button, cps, start_delay_seconds, limit_enabled, max_clicks, target_hwnd):
        cps = max(1.0, min(float(cps), 100.0))
        start_delay_seconds = max(0.0, min(float(start_delay_seconds), 30.0))
        max_clicks = max(1, min(int(max_clicks), 100000))

        with self.lock:
            self.click_button = click_button
            self.interval_seconds = 1.0 / cps
            self.start_delay_seconds = start_delay_seconds
            self.limit_enabled = limit_enabled
            self.max_clicks = max_clicks
            self.target_hwnd = target_hwnd

    def start(self):
        if self.clicking.is_set():
            return

        self.click_count = 0
        self.clicking.set()
        self.worker_thread = threading.Thread(target=self._click_loop, daemon=True)
        self.worker_thread.start()
        self.on_status("준비 중...")

    def stop(self):
        if self.clicking.is_set():
            self.clicking.clear()
            self.on_status(f"정지됨 - 클릭 {self.click_count}회")

    def toggle(self):
        if self.clicking.is_set():
            self.stop()
        else:
            self.start()

    def _click_loop(self):
        with self.lock:
            delay = self.start_delay_seconds
            target_hwnd = self.target_hwnd

        if target_hwnd:
            if focus_window(target_hwnd):
                self.on_status("선택한 창 활성화됨")
                time.sleep(0.15)
            else:
                self.on_status("창 활성화 실패 - 현재 창에 입력됨")

        if delay > 0:
            deadline = time.monotonic() + delay
            while self.clicking.is_set() and time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                self.on_status(f"{remaining:.1f}초 후 시작")
                time.sleep(0.05)

        self.on_status("클릭 중")

        next_click_time = time.perf_counter()
        while self.clicking.is_set():
            with self.lock:
                button = self.click_button
                interval = self.interval_seconds
                limit_enabled = self.limit_enabled
                max_clicks = self.max_clicks

            self._single_click(button)
            self.click_count += 1

            if limit_enabled and self.click_count >= max_clicks:
                self.clicking.clear()
                self.on_status(f"완료 - 클릭 {self.click_count}회")
                return

            if self.click_count % 10 == 0:
                self.on_status(f"클릭 중 - {self.click_count}회")

            next_click_time += interval
            sleep_time = next_click_time - time.perf_counter()
            if sleep_time > 0:
                time.sleep(sleep_time)
            else:
                next_click_time = time.perf_counter()

    @staticmethod
    def _single_click(button):
        if button == "space":
            AutoClicker._press_space()
            return

        if button == "right":
            down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
        else:
            down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP

        user32.mouse_event(down, 0, 0, 0, 0)
        user32.mouse_event(up, 0, 0, 0, 0)

    @staticmethod
    def _press_space():
        AutoClicker._send_space_key(pressed=True)
        time.sleep(0.06)
        AutoClicker._send_space_key(pressed=False)

    @staticmethod
    def _send_space_key(pressed):
        flags = KEYEVENTF_SCANCODE
        if not pressed:
            flags |= KEYEVENTF_KEYUP

        input_event = INPUT(
            type=INPUT_KEYBOARD,
            union=INPUT_UNION(
                ki=KEYBDINPUT(0, SC_SPACE, flags, 0, None)
            ),
        )
        user32.SendInput(1, ctypes.byref(input_event), ctypes.sizeof(INPUT))


class HotkeyListener(threading.Thread):
    def __init__(self, on_start_stop, on_stop, on_quit):
        super().__init__(daemon=True)
        self.on_start_stop = on_start_stop
        self.on_stop = on_stop
        self.on_quit = on_quit
        self.running = True
        self.thread_id = None

    def run(self):
        self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        hotkeys = {
            1: (VK_F5, self.on_start_stop),
            2: (VK_F6, self.on_stop),
            3: (VK_F8, self.on_quit),
        }

        for hotkey_id, (vk_code, _) in hotkeys.items():
            user32.RegisterHotKey(None, hotkey_id, MOD_NOREPEAT, vk_code)

        msg = ctypes.wintypes.MSG()
        try:
            while self.running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == WM_HOTKEY and msg.wParam in hotkeys:
                    hotkeys[msg.wParam][1]()
        finally:
            for hotkey_id in hotkeys:
                user32.UnregisterHotKey(None, hotkey_id)

    def shutdown(self):
        self.running = False
        if self.thread_id is not None:
            user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Python Auto Clicker")
        self.geometry("460x500")
        self.resizable(False, False)

        self.status_var = tk.StringVar(value="대기 중")
        self.button_var = tk.StringVar(value="left")
        self.cps_var = tk.DoubleVar(value=10.0)
        self.delay_var = tk.DoubleVar(value=0.0)
        self.limit_var = tk.BooleanVar(value=False)
        self.max_clicks_var = tk.IntVar(value=100)
        self.target_window_var = tk.StringVar(value="현재 활성 창 사용")
        self.target_windows = {}

        self.clicker = AutoClicker(self.set_status)
        self.hotkeys = HotkeyListener(
            on_start_stop=lambda: self.after(0, self.toggle_clicking),
            on_stop=lambda: self.after(0, self.stop_clicking),
            on_quit=lambda: self.after(0, self.safe_quit),
        )

        self._build_ui()
        self.refresh_windows()
        self.protocol("WM_DELETE_WINDOW", self.safe_quit)
        self.hotkeys.start()

    def _build_ui(self):
        root = ttk.Frame(self, padding=18)
        root.pack(fill="both", expand=True)

        title = ttk.Label(root, text="Auto Clicker", font=("Segoe UI", 18, "bold"))
        title.pack(anchor="w")

        ttk.Label(root, text="F5 시작/정지    F6 정지    F8 종료").pack(anchor="w", pady=(2, 16))

        target_frame = ttk.LabelFrame(root, text="대상 창", padding=10)
        target_frame.pack(fill="x")
        self.target_combo = ttk.Combobox(
            target_frame,
            textvariable=self.target_window_var,
            state="readonly",
            width=42,
        )
        self.target_combo.grid(row=0, column=0, sticky="ew")
        ttk.Button(target_frame, text="새로고침", command=self.refresh_windows).grid(row=0, column=1, padx=(8, 0))
        target_frame.columnconfigure(0, weight=1)

        button_frame = ttk.LabelFrame(root, text="마우스 버튼", padding=10)
        button_frame.pack(fill="x", pady=(10, 0))
        ttk.Radiobutton(button_frame, text="왼쪽 클릭", value="left", variable=self.button_var).pack(side="left")
        ttk.Radiobutton(button_frame, text="오른쪽 클릭", value="right", variable=self.button_var).pack(side="left", padx=18)
        ttk.Radiobutton(button_frame, text="스페이스", value="space", variable=self.button_var).pack(side="left")

        speed_frame = ttk.LabelFrame(root, text="속도", padding=10)
        speed_frame.pack(fill="x", pady=10)
        ttk.Label(speed_frame, text="초당 클릭 수").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(speed_frame, from_=1, to=100, increment=1, textvariable=self.cps_var, width=8).grid(row=0, column=1, sticky="e")
        speed_frame.columnconfigure(1, weight=1)

        delay_frame = ttk.LabelFrame(root, text="시작 지연", padding=10)
        delay_frame.pack(fill="x")
        ttk.Label(delay_frame, text="시작 전 대기(초)").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(delay_frame, from_=0, to=30, increment=0.5, textvariable=self.delay_var, width=8).grid(row=0, column=1, sticky="e")
        delay_frame.columnconfigure(1, weight=1)

        limit_frame = ttk.LabelFrame(root, text="클릭 제한", padding=10)
        limit_frame.pack(fill="x", pady=10)
        ttk.Checkbutton(limit_frame, text="횟수 제한 사용", variable=self.limit_var).grid(row=0, column=0, sticky="w")
        ttk.Spinbox(limit_frame, from_=1, to=100000, increment=10, textvariable=self.max_clicks_var, width=10).grid(row=0, column=1, sticky="e")
        limit_frame.columnconfigure(1, weight=1)

        controls = ttk.Frame(root)
        controls.pack(fill="x", pady=(4, 10))
        ttk.Button(controls, text="시작 / 정지", command=self.toggle_clicking).pack(side="left", fill="x", expand=True)
        ttk.Button(controls, text="정지", command=self.stop_clicking).pack(side="left", fill="x", expand=True, padx=(8, 0))

        status = ttk.Label(root, textvariable=self.status_var, font=("Segoe UI", 11, "bold"))
        status.pack(anchor="w", pady=(4, 0))

    def refresh_windows(self):
        current = self.target_window_var.get()
        self.target_windows = {"현재 활성 창 사용": None}

        for hwnd, title in list_visible_windows():
            if hwnd == self.winfo_id():
                continue
            display = f"{title}  [0x{hwnd:08X}]"
            self.target_windows[display] = hwnd

        values = list(self.target_windows.keys())
        self.target_combo["values"] = values
        if current in self.target_windows:
            self.target_window_var.set(current)
        else:
            roblox_choice = next((item for item in values if "roblox" in item.lower()), None)
            self.target_window_var.set(roblox_choice or "현재 활성 창 사용")

    def selected_target_hwnd(self):
        return self.target_windows.get(self.target_window_var.get())

    def apply_settings(self):
        try:
            self.clicker.configure(
                self.button_var.get(),
                self.cps_var.get(),
                self.delay_var.get(),
                self.limit_var.get(),
                self.max_clicks_var.get(),
                self.selected_target_hwnd(),
            )
            return True
        except (tk.TclError, ValueError):
            messagebox.showerror("입력 오류", "숫자 값을 올바르게 입력해줘.")
            return False

    def toggle_clicking(self):
        if self.clicker.clicking.is_set():
            self.clicker.stop()
            return

        if self.apply_settings():
            self.clicker.start()

    def stop_clicking(self):
        self.clicker.stop()

    def set_status(self, text):
        self.after(0, self.status_var.set, text)

    def safe_quit(self):
        self.clicker.stop()
        self.hotkeys.shutdown()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
