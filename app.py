"""Mouse Recorder: record mouse movements and clicks, then play them back."""

import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pynput import keyboard, mouse

import recorder

RECORD_KEY = keyboard.Key.f8
PLAY_KEY = keyboard.Key.f9
STOP_KEY = keyboard.Key.esc

FILETYPES = [("Mouse recording", "*.json"), ("All files", "*.*")]


class App:
    def __init__(self, root):
        self.root = root
        self.recorder = recorder.Recorder()
        self.events = []
        self.stop_playback = threading.Event()
        self.playing = False
        # Other threads must not touch Tk, so they post work here.
        self.tasks = queue.Queue()

        self._build_ui()

        self.mouse_listener = mouse.Listener(
            on_move=lambda x, y, *_: self.recorder.add_move(x, y),
            on_click=lambda x, y, button, pressed, *_: self.recorder.add_click(
                x, y, button.name, pressed
            ),
            on_scroll=lambda x, y, dx, dy, *_: self.recorder.add_scroll(x, y, dx, dy),
        )
        self.key_listener = keyboard.Listener(on_press=self._on_key)
        self.mouse_listener.start()
        self.key_listener.start()

        root.protocol("WM_DELETE_WINDOW", self.close)
        self._refresh()
        self._run_tasks()

    def _build_ui(self):
        self.root.title("Mouse Recorder")
        self.root.resizable(False, False)
        frame = ttk.Frame(self.root, padding=12)
        frame.grid()

        self.record_button = ttk.Button(frame, command=self.toggle_record)
        self.record_button.grid(row=0, column=0, padx=4, sticky="ew")
        self.play_button = ttk.Button(frame, command=self.toggle_play)
        self.play_button.grid(row=0, column=1, padx=4, sticky="ew")

        ttk.Label(frame, text="Repeat (0 = forever)").grid(row=1, column=0, pady=(10, 0), sticky="w")
        self.repeats = tk.StringVar(value="1")
        ttk.Spinbox(frame, from_=0, to=9999, textvariable=self.repeats, width=8).grid(
            row=1, column=1, pady=(10, 0), sticky="e"
        )

        ttk.Label(frame, text="Speed").grid(row=2, column=0, pady=(6, 0), sticky="w")
        self.speed = tk.StringVar(value="1.0")
        ttk.Combobox(
            frame, textvariable=self.speed, values=("0.5", "1.0", "2.0", "4.0"), width=6
        ).grid(row=2, column=1, pady=(6, 0), sticky="e")

        self.save_button = ttk.Button(frame, text="Save…", command=self.save)
        self.save_button.grid(row=3, column=0, padx=4, pady=(10, 0), sticky="ew")
        self.load_button = ttk.Button(frame, text="Load…", command=self.load)
        self.load_button.grid(row=3, column=1, padx=4, pady=(10, 0), sticky="ew")

        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status).grid(row=4, column=0, columnspan=2, pady=(10, 0))
        ttk.Label(frame, text="F8 record · F9 play · Esc stop", foreground="gray").grid(
            row=5, column=0, columnspan=2
        )

    def _refresh(self, message=None):
        recording = self.recorder.recording
        idle = not recording and not self.playing
        self.record_button.config(
            text="■ Stop" if recording else "● Record",
            state="disabled" if self.playing else "normal",
        )
        self.play_button.config(
            text="■ Stop" if self.playing else "▶ Play",
            state="normal" if self.playing or (idle and self.events) else "disabled",
        )
        self.save_button.config(state="normal" if idle and self.events else "disabled")
        self.load_button.config(state="normal" if idle else "disabled")

        if message is None:
            if recording:
                message = "Recording…"
            elif self.playing:
                message = "Playing…"
            elif self.events:
                message = f"{len(self.events)} events, {self.events[-1][0]:.1f} s"
            else:
                message = "Nothing recorded yet"
        self.status.set(message)

    def toggle_record(self, from_button=True):
        if self.playing:
            return
        if self.recorder.recording:
            self.events = self.recorder.stop(drop_last_click=from_button)
        else:
            self.recorder.start()
        self._refresh()

    def toggle_play(self):
        if self.playing:
            self.stop_playback.set()
            return
        if self.recorder.recording or not self.events:
            return
        try:
            repeats = int(self.repeats.get())
            speed = float(self.speed.get())
            if repeats < 0 or not 0 < speed <= 100:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Mouse Recorder",
                "Repeat must be a whole number (0 or more) and speed between 0 and 100.",
            )
            return

        self.playing = True
        self.stop_playback.clear()
        self._refresh()
        threading.Thread(target=self._play, args=(repeats, speed), daemon=True).start()

    def _play(self, repeats, speed):
        error = None
        try:
            recorder.play(
                self.events,
                mouse.Controller(),
                {button.name: button for button in mouse.Button},
                self.stop_playback,
                repeats,
                speed,
            )
        except Exception as exception:
            error = f"Playback failed: {exception}"
        self.tasks.put(lambda: self._play_done(error))

    def _play_done(self, error):
        self.playing = False
        self._refresh(error)

    def _on_key(self, key, *_):
        if key == RECORD_KEY:
            self.tasks.put(lambda: self.toggle_record(from_button=False))
        elif key == PLAY_KEY:
            self.tasks.put(self.toggle_play)
        elif key == STOP_KEY:
            # Set directly so playback stops even if the window is busy.
            self.stop_playback.set()
            if self.recorder.recording:
                self.tasks.put(self._stop_recording)

    def _stop_recording(self):
        if self.recorder.recording:
            self.toggle_record(from_button=False)

    def _run_tasks(self):
        while not self.tasks.empty():
            self.tasks.get()()
        self.root.after(20, self._run_tasks)

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=FILETYPES)
        if not path:
            return
        try:
            recorder.save(path, self.events)
        except OSError as error:
            messagebox.showerror("Mouse Recorder", f"Could not save: {error}")

    def load(self):
        path = filedialog.askopenfilename(filetypes=FILETYPES)
        if not path:
            return
        try:
            self.events = recorder.load(path)
        except (OSError, ValueError) as error:
            messagebox.showerror("Mouse Recorder", f"Could not load: {error}")
        self._refresh()

    def close(self):
        self.stop_playback.set()
        self.mouse_listener.stop()
        self.key_listener.stop()
        self.root.destroy()


def main():
    if sys.platform == "win32":
        # Without this, display scaling makes recorded and replayed positions differ.
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
