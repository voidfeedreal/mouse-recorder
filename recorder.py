"""Record and replay mouse events. No GUI code here.

An event is a list: [seconds, kind, x, y, *extra]
  ["move"]                      -> no extra
  ["click", button, pressed]
  ["scroll", dx, dy]
"""

import json
import threading
import time

FORMAT_VERSION = 1


class Recorder:
    """Collects events. The add_* methods are called from the listener thread."""

    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.events = []
        self.recording = False
        self._start = None
        self._held = set()

    def start(self):
        self.events = []
        self._start = None
        self._held = set()
        self.recording = True

    def stop(self, drop_last_click=False):
        """Stop recording.

        drop_last_click removes the final left press and everything after it,
        so that clicking the app's own Stop button is not replayed.
        """
        self.recording = False
        if drop_last_click:
            for i in range(len(self.events) - 1, -1, -1):
                event = self.events[i]
                if event[1] == "click" and event[4] == "left" and event[5]:
                    del self.events[i:]
                    break
        return self.events

    def _add(self, kind, x, y, *extra):
        if not self.recording:
            return
        now = self.clock()
        if self._start is None:
            self._start = now
        self.events.append([round(now - self._start, 4), kind, int(x), int(y), *extra])

    def add_move(self, x, y):
        self._add("move", x, y)

    def add_click(self, x, y, button, pressed):
        if not self.recording:
            return
        if pressed:
            self._held.add(button)
        elif button in self._held:
            self._held.discard(button)
        else:
            # Release of the click that started the recording.
            return
        self._add("click", x, y, button, bool(pressed))

    def add_scroll(self, x, y, dx, dy):
        self._add("scroll", x, y, dx, dy)


def play(events, mouse, buttons, stop, repeats=1, speed=1.0):
    """Replay events, blocking until done or until `stop` is set.

    mouse   -- object with position, press, release and scroll (pynput Controller)
    buttons -- maps a button name to whatever mouse.press expects
    stop    -- threading.Event
    repeats -- number of loops, 0 means forever
    """
    if speed <= 0:
        raise ValueError("speed must be greater than 0")
    if not events:
        return
    held = set()
    done = 0
    try:
        while not stop.is_set() and (repeats == 0 or done < repeats):
            # Time against the loop start so small delays don't add up.
            start = time.perf_counter()
            for t, kind, x, y, *extra in events:
                delay = start + t / speed - time.perf_counter()
                if stop.wait(max(delay, 0)):
                    return
                mouse.position = (x, y)
                if kind == "click":
                    name, pressed = extra
                    button = buttons.get(name)
                    if button is None:
                        continue
                    if pressed:
                        mouse.press(button)
                        held.add(button)
                    else:
                        mouse.release(button)
                        held.discard(button)
                elif kind == "scroll":
                    mouse.scroll(*extra)
            done += 1
            # Short gap so a tiny recording on "forever" can't spin the CPU.
            stop.wait(0.05)
    finally:
        # Never leave a button stuck down.
        for button in held:
            mouse.release(button)


def save(path, events):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": FORMAT_VERSION, "events": events}, f)


def load(path):
    """Read a recording, raising ValueError if the file is not one."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    try:
        if data["version"] != FORMAT_VERSION:
            raise ValueError("unsupported recording version")
        events = data["events"]
        for t, kind, x, y, *extra in events:
            if not all(isinstance(n, (int, float)) for n in (t, x, y)):
                raise ValueError("bad number")
            if len(extra) != {"move": 0, "click": 2, "scroll": 2}[kind]:
                raise ValueError("bad event")
    except (KeyError, TypeError) as error:
        raise ValueError("not a mouse recording") from error
    return events
