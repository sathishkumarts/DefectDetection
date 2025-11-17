"""Entrypoint to run the web app."""
from web.server import app, socketio


if __name__ == '__main__':
    print("[SERVER] REAL-TIME INDUSTRIAL DEFECT PREDICTOR STARTED")
    print("[SERVER] Access at: http://localhost:5000")
    print("[SERVER] Using threading mode for SocketIO")
    socketio.run(app, debug=False, host='0.0.0.0', port=5000, use_reloader=False, allow_unsafe_werkzeug=True)
