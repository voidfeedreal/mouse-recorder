# Mouse Recorder

A small desktop app that records your mouse (movement, clicks, scrolling) and plays it back.

## Run

Needs Python 3.8 or newer.

```bash
pip install -r requirements.txt
python app.py
```

## Use

| Action | Button | Key |
| --- | --- | --- |
| Start / stop recording | Record | F8 |
| Start / stop playback | Play | F9 |
| Stop anything | | Esc |

- **Repeat**: how many times to play. `0` loops until you stop it.
- **Speed**: `2.0` plays twice as fast.
- **Save / Load**: keep recordings as `.json` files.

The keys work even when the window is not focused.

## Build a standalone app

Run this on the system you want the app for:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name MouseRecorder app.py
```

The result is in `dist/`.

## Platform notes

- **Windows**: works as is. To control programs running as administrator, run this app as administrator too.
- **macOS**: allow your terminal (or the built app) under System Settings → Privacy & Security → Accessibility and Input Monitoring.
- **Linux**: needs an X11 session (Wayland blocks global mouse control) and Tkinter (`sudo apt install python3-tk`).

## Test

```bash
python -m unittest
```
