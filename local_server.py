"""Start RoleLens only after acquiring its fixed loopback address."""
from http.server import HTTPServer
import socket
import sys
import threading
import webbrowser


ADDRESS = ("127.0.0.1", 8765)
URL = "http://127.0.0.1:8765"


class LocalServer(HTTPServer):
    # Windows permits multiple listeners with SO_REUSEADDR. Request exclusive use.
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def open_page():
    try:
        if webbrowser.open(URL):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Open the address above in your browser.", flush=True)


def run(handler, *, launch=False):
    try:
        server = LocalServer(ADDRESS, handler)
    except OSError:
        print("RoleLens could not start on port 8765. Check for another running "
              "copy or a port restriction. No browser was opened.", file=sys.stderr)
        return 1
    with server:
        print(f"RoleLens running at {URL}", flush=True)
        if launch:
            threading.Thread(target=open_page, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
