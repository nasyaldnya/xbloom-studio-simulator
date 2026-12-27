"""Local only. Run python lab.py, then open http://127.0.0.1:8765."""
import json
import multiprocessing as mp
import queue
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from engine import SCENARIOS, worker
from profiles import identify, LIMIT
from share_recipe import fetch as fetch_shared_recipe

ADDR = ("127.0.0.1", 8765)
HOST = "%s:%s" % ADDR
WEB = Path(__file__).resolve().parent / "web"
STATIC = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css",
          "/data/trials.json": "data/trials.json",
          "/brew-charts.js": "brew-charts.js", "/brew-charts.css": "brew-charts.css",
          "/brew-charts.js.LEGAL.txt": "brew-charts.js.LEGAL.txt",
          "/black.png": "photos/black.png", "/white.png": "photos/white.png"}
MIME = {".html":"text/html", ".css":"text/css", ".js":"text/javascript",
        ".png":"image/png", ".txt":"text/plain", ".svg":"image/svg+xml", ".json":"application/json"}


class Lab:
    def __init__(self):
        self.images = {}
        self.jobs = {}
        self.last = time.monotonic()

    def stop(self, slot):
        job = self.jobs.pop(slot, None)
        if job:
            proc, pipe, _ = job
            if proc.is_alive():
                proc.terminate()
            proc.join(2)
            if proc.is_alive():
                proc.kill()
                proc.join()
            pipe.close()

    def start(self, slot, scenario):
        image = self.images[slot]
        if scenario not in SCENARIOS or not identify(image)["version"]:
            raise ValueError()
        self.stop(slot)
        pipe = mp.Queue(64)
        proc = mp.Process(target=worker, args=(image, scenario, pipe), daemon=True)
        proc.start()
        self.jobs[slot] = proc, pipe, dict(status="running", points=[], events=[])

    def poll(self, slot):
        if slot not in self.jobs:
            return dict(status="idle", points=[], events=[])
        proc, pipe, data = self.jobs[slot]
        while data["status"] == "running":
            try:
                message = pipe.get_nowait()
            except queue.Empty:
                if not proc.is_alive():
                    data["status"] = "error"
                break
            if isinstance(message, str):
                data["status"] = message
            else:
                point, events = message
                data["points"].append(point)
                data["events"].extend(events)
        return data


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, value, code=200, mime="application/json"):
        buf = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(buf)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; object-src 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(buf)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.reply({}, 403)
        if self.path in STATIC:
            path = WEB / STATIC[self.path]
            return self.reply(path.read_bytes(), mime=MIME[path.suffix])
        if self.path == "/api/status":
            lab.last = time.monotonic()
            return self.reply({key:lab.poll(key) for key in "AB"})
        self.reply({}, 404)

    def do_POST(self):
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST
                or self.headers.get("X-J15") != "local"):
            return self.reply({}, 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= LIMIT:
                raise ValueError()
            if self.path == "/api/share":
                if not 1 <= size <= 2048:
                    return self.reply({"error":"invalid_share"}, 400)
                lab.last = time.monotonic()
                try:
                    return self.reply(fetch_shared_recipe(self.rfile.read(size).decode("utf-8")))
                except (ValueError, OSError, AttributeError) as exc:
                    error = "invalid_share" if str(exc) == "invalid_share" else "share_unavailable"
                    return self.reply({"error":error}, 400)
            _, api, action, slot = self.path.split("/")
            if api != "api" or slot not in ("A", "B"):
                raise ValueError()
            payload = self.rfile.read(size)
            lab.last = time.monotonic()
            if action == "load":
                info = identify(payload)
                lab.stop(slot)
                lab.images[slot] = payload
                return self.reply(info)
            if action == "start":
                lab.start(slot, payload.decode("ascii"))
            elif action == "stop":
                lab.stop(slot)
            elif action == "clear":
                lab.stop(slot)
                lab.images.pop(slot, None)
            else:
                raise ValueError()
            self.reply({"ok":True})
        except (ValueError, KeyError, OSError, TypeError):
            self.reply({"error":"invalid input"}, 400)


if __name__ == "__main__":
    mp.freeze_support()
    lab = Lab()
    with HTTPServer(ADDR, Handler) as server:
        server.timeout = 1
        print("http://"+HOST+"   Ctrl+C to stop", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open("http://"+HOST)
        try:
            while time.monotonic()-lab.last < 300:
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            for key in "AB":
                lab.stop(key)
