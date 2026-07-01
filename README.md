# Desktop Journey

Windows-only desktop pet prototype built with Python and PySide6.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run

```powershell
python main.py
```

The app creates a transparent always-on-top overlay above the Windows taskbar.
For v1.0.0, bottom taskbars are the supported layout.

## Controls

- Click the pomodoro button to start or pause.
- Click reset to reset the current pomodoro session.
- Press `Esc` while the overlay is focused to quit.

## Assets

The first version uses generated placeholder pixel art. Replace files in
`assets/` with the same names and dimensions to swap in final art.
