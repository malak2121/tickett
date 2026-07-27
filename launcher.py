import webbrowser
import threading
import time
import sys
import os
import traceback

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def log_error(message):
    log_path = os.path.join(os.path.dirname(sys.executable), "launcher_error.txt")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(message + "\n")

def run_flask():
    try:
        from app import create_app
        from app.models import db

        flask_app = create_app()
        with flask_app.app_context():
            db.create_all()
        flask_app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
    except Exception:
        log_error(traceback.format_exc())

if __name__ == "__main__":
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()

    time.sleep(4)  # un peu plus de marge
    webbrowser.open("http://127.0.0.1:5000")

    flask_thread.join()