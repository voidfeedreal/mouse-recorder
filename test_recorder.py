import os
import tempfile
import threading
import unittest

import recorder


class FakeMouse:
    def __init__(self):
        self.log = []

    @property
    def position(self):
        return self.log[-1]

    @position.setter
    def position(self, value):
        self.log.append(value)

    def press(self, button):
        self.log.append(("press", button))

    def release(self, button):
        self.log.append(("release", button))

    def scroll(self, dx, dy):
        self.log.append(("scroll", dx, dy))


BUTTONS = {"left": "L"}


class RecorderTest(unittest.TestCase):
    def test_records_relative_times_and_ignores_when_stopped(self):
        ticks = iter([10.0, 10.5])
        r = recorder.Recorder(clock=lambda: next(ticks))
        r.add_move(1, 1)
        r.start()
        r.add_move(2, 3)
        r.add_scroll(2, 3, 0, -1)
        r.stop()
        r.add_move(4, 4)
        self.assertEqual(r.events, [[0.0, "move", 2, 3], [0.5, "scroll", 2, 3, 0, -1]])

    def test_skips_release_of_the_click_that_started_recording(self):
        r = recorder.Recorder()
        r.start()
        r.add_click(0, 0, "left", False)
        self.assertEqual(r.events, [])

    def test_drops_click_on_stop_button(self):
        r = recorder.Recorder()
        r.start()
        for pressed in (True, False, True, False):
            r.add_click(0, 0, "left", pressed)
        r.add_move(5, 5)
        self.assertEqual(len(r.stop(drop_last_click=True)), 2)


class PlayTest(unittest.TestCase):
    def test_replays_in_order_and_repeats(self):
        events = [
            [0, "move", 1, 2],
            [0.01, "click", 1, 2, "left", True],
            [0.02, "click", 1, 2, "left", False],
            [0.03, "scroll", 1, 2, 0, -1],
        ]
        mouse = FakeMouse()
        recorder.play(events, mouse, BUTTONS, threading.Event(), repeats=2, speed=10)
        once = [(1, 2), (1, 2), ("press", "L"), (1, 2), ("release", "L"), (1, 2), ("scroll", 0, -1)]
        self.assertEqual(mouse.log, once * 2)

    def test_stop_releases_held_button(self):
        events = [[0, "click", 0, 0, "left", True], [60, "click", 0, 0, "left", False]]
        mouse, stop = FakeMouse(), threading.Event()
        threading.Timer(0.1, stop.set).start()
        recorder.play(events, mouse, BUTTONS, stop, repeats=0)
        self.assertEqual(mouse.log[-1], ("release", "L"))


class FileTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "r.json")

    def test_round_trip(self):
        events = [[0.0, "move", 1, 2], [0.1, "click", 1, 2, "left", True]]
        recorder.save(self.path, events)
        self.assertEqual(recorder.load(self.path), events)

    def test_rejects_other_files(self):
        for text in ("nope", "[]", "{}", '{"version": 1, "events": [[0, "jump", 1, 1]]}'):
            with open(self.path, "w") as f:
                f.write(text)
            with self.assertRaises(ValueError, msg=text):
                recorder.load(self.path)


if __name__ == "__main__":
    unittest.main()
