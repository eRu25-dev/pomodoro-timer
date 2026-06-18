#!/usr/bin/env python3
import sys
import time
import threading
import termios
import tty
import select
import os

WORK_MINUTES = 25
SHORT_BREAK_MINUTES = 5
LONG_BREAK_MINUTES = 15
SESSIONS_BEFORE_LONG_BREAK = 4

BAR_WIDTH = 40

TOMATO = "🍅"
COFFEE = "☕"
CHECK  = "✅"

CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RESET  = "\033[0m"
CLEAR  = "\033[2J\033[H"


def color_bar(filled: int, total: int, color: str) -> str:
    done = int(filled / total * BAR_WIDTH)
    bar = "█" * done + "░" * (BAR_WIDTH - done)
    pct = filled / total * 100
    return f"{color}[{bar}]{RESET} {pct:5.1f}%"


def fmt_time(seconds: int) -> str:
    m, s = divmod(max(0, seconds), 60)
    return f"{m:02d}:{s:02d}"


def beep(n: int = 3):
    for _ in range(n):
        sys.stdout.write("\a")
        sys.stdout.flush()
        time.sleep(0.2)


def clear_line():
    sys.stdout.write("\033[2K\r")


class Pomodoro:
    def __init__(self):
        self.session = 0
        self.phase = "work"      # "work" | "break"
        self.paused = False
        self.skip = False
        self.quit = False
        self.elapsed = 0
        self._lock = threading.Lock()

    def total_for_phase(self) -> int:
        if self.phase == "work":
            return WORK_MINUTES * 60
        long_break = (self.session % SESSIONS_BEFORE_LONG_BREAK == 0 and self.session > 0)
        return (LONG_BREAK_MINUTES if long_break else SHORT_BREAK_MINUTES) * 60

    def phase_label(self) -> str:
        if self.phase == "work":
            return f"{TOMATO} {BOLD}{CYAN}集中タイム{RESET}"
        long_break = (self.session % SESSIONS_BEFORE_LONG_BREAK == 0 and self.session > 0)
        return f"{COFFEE} {BOLD}{'長め' if long_break else '短め'}の休憩{RESET}"

    def phase_color(self) -> str:
        return CYAN if self.phase == "work" else GREEN

    def render(self):
        total = self.total_for_phase()
        remaining = total - self.elapsed
        color = self.phase_color()

        tomatoes = TOMATO * self.session + DIM + "○" * (SESSIONS_BEFORE_LONG_BREAK - (self.session % SESSIONS_BEFORE_LONG_BREAK or SESSIONS_BEFORE_LONG_BREAK)) + RESET

        lines = [
            "",
            f"  {BOLD}ポモドーロタイマー{RESET}  セッション {BOLD}{self.session}{RESET}",
            f"  {tomatoes}",
            "",
            f"  {self.phase_label()}",
            "",
            f"  {color_bar(self.elapsed, total, color)}",
            "",
            f"  残り時間  {BOLD}{color}{fmt_time(remaining)}{RESET}  /  {fmt_time(total)}",
            "",
        ]

        if self.paused:
            lines.append(f"  {YELLOW}{BOLD}⏸  一時停止中{RESET}")
        else:
            lines.append(f"  {DIM}動作中...{RESET}")

        lines += [
            "",
            f"  {DIM}[Space] 一時停止/再開   [S] スキップ   [Q] 終了{RESET}",
            "",
        ]

        sys.stdout.write(CLEAR)
        sys.stdout.write("\n".join(lines))
        sys.stdout.flush()

    def input_thread(self):
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while not self.quit:
                r, _, _ = select.select([sys.stdin], [], [], 0.1)
                if r:
                    ch = sys.stdin.read(1).lower()
                    with self._lock:
                        if ch == " ":
                            self.paused = not self.paused
                        elif ch == "s":
                            self.skip = True
                            self.paused = False
                        elif ch in ("q", "\x03"):
                            self.quit = True
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def run(self):
        t = threading.Thread(target=self.input_thread, daemon=True)
        t.start()

        self.session = 0
        self.phase = "work"

        while not self.quit:
            self.elapsed = 0
            self.skip = False
            total = self.total_for_phase()

            while self.elapsed < total and not self.skip and not self.quit:
                with self._lock:
                    pass
                self.render()
                if not self.paused:
                    self.elapsed += 1
                time.sleep(1)

            if self.quit:
                break

            if not self.skip:
                beep(3 if self.phase == "work" else 2)

            if self.phase == "work":
                self.session += 1
                self.phase = "break"
            else:
                self.phase = "work"

        sys.stdout.write(CLEAR)
        sys.stdout.write(f"\n  {CHECK} お疲れさまでした！ 完了セッション: {BOLD}{self.session}{RESET}\n\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if not sys.stdin.isatty():
        print("このプログラムはターミナルで実行してください。")
        sys.exit(1)
    try:
        Pomodoro().run()
    except KeyboardInterrupt:
        sys.stdout.write(CLEAR)
        print("\n  終了しました。\n")
