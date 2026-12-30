"""Drive PantryPilot in headless Chrome against a temporary database.

Needs google-chrome and the websocket-client package.
"""

import base64
from contextlib import contextmanager
import json
import logging
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import websocket
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from app import create_app  # noqa: E402


class Tab:
    def __init__(self, devtools: str, base_url: str):
        request = urllib.request.Request(f"{devtools}/json/new?about:blank", method="PUT")
        with urllib.request.urlopen(request) as response:
            address = json.load(response)["webSocketDebuggerUrl"]
        self.socket = websocket.create_connection(address, timeout=20)
        self.base_url = base_url
        self.message_id = 0
        self.size(1300)

    def command(self, method: str, **params) -> dict:
        """Send any Chrome DevTools Protocol command."""
        self.message_id += 1
        self.socket.send(json.dumps({"id": self.message_id, "method": method, "params": params}))
        while True:
            reply = json.loads(self.socket.recv())
            if reply.get("id") == self.message_id:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error']}")
                return reply["result"]

    def js(self, expression: str):
        """Evaluate JavaScript, awaiting promises, and return its JSON value."""
        result = self.command(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True
        )
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    def wait(self, expression: str, timeout: float = 5):
        """Wait until the expression is truthy and return it; raise if it never is."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = self.js(expression)
            if value:
                return value
            time.sleep(0.05)
        raise TimeoutError(expression)

    def go(self, path: str) -> None:
        self.js("window.leaving = true")
        self.command("Page.navigate", url=self.base_url + path)
        self.wait("!window.leaving && document.readyState === 'complete'", 15)

    def size(self, width: int, height: int = 800) -> None:
        self.command(
            "Emulation.setDeviceMetricsOverride",
            width=width, height=height, deviceScaleFactor=1, mobile=width <= 760,
        )

    def scheme(self, name: str) -> None:
        self.command(
            "Emulation.setEmulatedMedia",
            features=[{"name": "prefers-color-scheme", "value": name}],
        )

    def screenshot(self, path: str) -> None:
        Path(path).write_bytes(base64.b64decode(self.command("Page.captureScreenshot")["data"]))


@contextmanager
def pantry_browser(items: int = 0):
    """Yield (Flask test client, Tab) sharing a temporary pantry with extra items."""
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        app = create_app({"TESTING": True, "DATABASE": f"{directory}/pantry.db"})
        client = app.test_client()
        for index in range(items):
            client.post(
                "/items", data={"name": f"Test item {index:03}", "store_id": "1", "quantity": "2"}
            )
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        profile = Path(directory) / "chrome"
        chrome = subprocess.Popen(
            [
                "google-chrome", "--headless=new", "--remote-debugging-port=0",
                "--remote-allow-origins=*", "--no-first-run", f"--user-data-dir={profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            port_file = profile / "DevToolsActivePort"
            deadline = time.monotonic() + 15
            while not (port_file.exists() and port_file.read_text().strip()):
                if time.monotonic() > deadline:
                    raise TimeoutError("Chrome did not start")
                time.sleep(0.1)
            port = port_file.read_text().split()[0]
            yield client, Tab(f"http://127.0.0.1:{port}", f"http://127.0.0.1:{server.server_port}")
        finally:
            chrome.terminate()
            chrome.wait()
            server.shutdown()
