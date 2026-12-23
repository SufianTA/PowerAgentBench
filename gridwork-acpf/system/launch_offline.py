"""Start the self-contained browser workspace. Standard library only."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import webbrowser


class Viewer(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status":"browser"}).encode())
        else:
            super().do_GET()


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent / "web"
    if not (directory / "vendor/pyodide/ready.json").is_file():
        raise SystemExit("Use the built offline bundle, which includes its scientific runtime.")
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Viewer, directory=str(directory))) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"PowerGrid is running at {url} — close this window to stop.", flush=True)
        webbrowser.open(url)
        server.serve_forever()
