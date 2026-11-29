"""Serve the checkout page and route API requests to local Python backends."""

import argparse
import json
from http.client import HTTPConnection, HTTPException
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


FRONTEND = Path(__file__).resolve().parent
SWAGGER = FRONTEND / "node_modules" / "swagger-ui-dist"
STATIC_FILES = {
    "/": FRONTEND / "index.html",
    "/index.html": FRONTEND / "index.html",
    "/app.js": FRONTEND / "app.js",
    "/styles.css": FRONTEND / "styles.css",
    "/docs/": FRONTEND / "docs" / "index.html",
    "/docs/swagger.js": FRONTEND / "docs" / "swagger.js",
    "/docs/swagger-ui.css": SWAGGER / "swagger-ui.css",
    "/docs/swagger-ui-bundle.js": SWAGGER / "swagger-ui-bundle.js",
    "/docs/swagger-ui-standalone-preset.js": SWAGGER / "swagger-ui-standalone-preset.js",
}


def serve(port, backend_ports):
    class FrontendHandler(SimpleHTTPRequestHandler):
        def do_GET(self):
            self.dispatch()

        def do_HEAD(self):
            self.dispatch()

        def do_POST(self):
            self.dispatch()

        def dispatch(self):
            host = self.headers.get("Host", "").partition(":")[0].lower()
            if host not in ("127.0.0.1", "localhost"):
                return self.send_error(403, "Use localhost or 127.0.0.1")

            try:
                target = urlsplit(self.path)
            except ValueError:
                return self.send_error(400)
            if target.scheme or target.netloc or not target.path.startswith("/"):
                return self.send_error(400)
            if target.path == "/api/inventory/reset":
                return self.reply_json(403, {"error": "use_orders_reset"})

            if target.path.startswith("/api/"):
                service, slash, endpoint = target.path.removeprefix("/api/").partition("/")
                if service not in backend_ports or not slash:
                    return self.reply_json(404, {"error": "not_found"})
                upstream_path = "/" + endpoint
                if target.query:
                    upstream_path += "?" + target.query
                return self.proxy(service, upstream_path)

            if self.command == "POST":
                return self.send_error(404)
            if target.path == "/docs":
                self.send_response(308)
                self.send_header("Location", "/docs/")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            asset = STATIC_FILES.get(target.path)
            if asset is None:
                return self.send_error(404)
            if asset.parent == SWAGGER and not asset.is_file():
                return self.send_error(503, "Install Swagger UI with npm --prefix frontend ci")
            if not asset.is_file():
                return self.send_error(404)
            if self.command == "HEAD":
                return super().do_HEAD()
            super().do_GET()

        def translate_path(self, path):
            return str(STATIC_FILES[urlsplit(path).path])

        def proxy(self, service, path):
            body = None
            if self.command == "POST":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    return self.reply_json(400, {"error": "invalid_content_length"})
                if not 0 <= length <= 1024 * 1024:
                    return self.reply_json(413, {"error": "invalid_body_size"})
                body = self.rfile.read(length)

            headers = {
                name: self.headers[name]
                for name in ("Content-Type", "X-Lab-Delay", "traceparent")
                if name in self.headers
            }
            upstream = HTTPConnection("127.0.0.1", backend_ports[service], timeout=15)
            try:
                upstream.request(self.command, path, body, headers)
                response = upstream.getresponse()
                data = response.read()
                status = response.status
                content_type = response.getheader("Content-Type", "application/octet-stream")
            except (OSError, HTTPException, ValueError):
                return self.reply_json(502, {"error": "backend_unavailable", "service": service})
            finally:
                upstream.close()

            self.reply(status, data, content_type)

        def reply_json(self, status, value):
            self.reply(status, json.dumps(value).encode(), "application/json")

        def reply(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", port), FrontendHandler) as server:
        print(f"Checkout: http://127.0.0.1:{server.server_port}/", flush=True)
        print(f"Swagger UI: http://127.0.0.1:{server.server_port}/docs/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--orders-port", type=int, default=8765)
    parser.add_argument("--inventory-port", type=int, default=8766)
    parser.add_argument("--monolith-port", type=int, default=8767)
    args = parser.parse_args()
    serve(args.port, {"orders": args.orders_port, "inventory": args.inventory_port, "monolith": args.monolith_port})
