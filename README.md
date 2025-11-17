# Real-Time Industrial Defect Predictor

This repository splits the single-file `aksh.py` into a small, modular project:

- `defect_predictor/` - core image processing and ML model scaffolding
- `web/` - Flask + SocketIO server that exposes the web UI and real-time streams
- `templates/` and `static/` - frontend assets
- `run.py` - entrypoint to start the server

Quick start (Windows PowerShell):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open http://localhost:5000 in a browser.

Notes:
- `aksh.py` is left untouched as a backup of your original single-file app.
- The predictor code is intentionally self-contained so you can import it in tests or other scripts.
