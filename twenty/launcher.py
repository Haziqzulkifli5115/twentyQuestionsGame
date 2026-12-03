import os
import socket
import sys
import threading
import time
import webbrowser

from . import settings

PREFERRED_PORT = 8401


def free_port(preferred=PREFERRED_PORT):
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return probe.getsockname()[1]
    raise RuntimeError("No free port on this computer.")


def quiet_streams():
    folder = settings.data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    log = open(folder / "game.log", "w", encoding="utf-8", buffering=1)
    if sys.stdout is None or settings.FROZEN:
        sys.stdout = log
    if sys.stderr is None or settings.FROZEN:
        sys.stderr = log


def start_server(port):
    import uvicorn

    from .api import app

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="game-server", daemon=True)
    thread.start()
    for _ in range(300):
        if server.started or not thread.is_alive():
            break
        time.sleep(0.05)
    return server, thread


def show_window(server, thread, url):
    import tkinter as tk

    root = tk.Tk()
    root.title(settings.APP_TITLE)
    root.geometry("420x190")
    root.configure(bg="#14161b")
    root.resizable(False, False)
    status = tk.StringVar(value=f"The game is running at\n{url}")
    tk.Label(root, text=settings.APP_TITLE, font=("Georgia", 16, "bold"), fg="#e9c46a", bg="#14161b").pack(pady=(16, 4))
    tk.Label(root, textvariable=status, fg="#e8e2d0", bg="#14161b", justify="center").pack()
    tk.Label(root, text="Close this window to stop the game.", fg="#8f8877", bg="#14161b").pack(pady=(6, 8))
    buttons = tk.Frame(root, bg="#14161b")
    buttons.pack()
    tk.Button(buttons, text="Open the game", width=16, command=lambda: webbrowser.open(url)).pack(side="left", padx=6)
    tk.Button(buttons, text="Quit", width=10, command=root.destroy).pack(side="left", padx=6)
    root.protocol("WM_DELETE_WINDOW", root.destroy)

    def watch():
        if not thread.is_alive():
            status.set("The game stopped unexpectedly.\nSee game.log in your data folder.")
            return
        root.after(1000, watch)

    root.after(1000, watch)
    root.mainloop()


def wait_in_console(url):
    print(f"{settings.APP_TITLE} is running at {url}")
    print("Close this window or press Ctrl+C to stop the game.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def main():
    quiet_streams()
    port = free_port()
    server, thread = start_server(port)
    url = f"http://127.0.0.1:{port}"
    if server.started:
        webbrowser.open(url)
    try:
        show_window(server, thread, url)
    except Exception:
        wait_in_console(url)
    server.should_exit = True
    thread.join(timeout=5)
    os._exit(0)


if __name__ == "__main__":
    main()
