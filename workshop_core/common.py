"""Shared local HTTP and trace helpers for the workshop."""

import json
import os
import re
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

DATA = Path(os.environ.get("LAB_DATA_DIR", ".lab"))
RESET_ENABLED = os.environ.get("WORKSHOP_RESET_ENABLED") == "1"
ORDERS_URL = "http://127.0.0.1:8765"
INVENTORY_URL = "http://127.0.0.1:8766"
RESERVE_TIMEOUT = 0.5
TRACE_STDOUT = os.environ.get("LAB_TRACE_STDOUT") == "1"
TRACEPARENT = re.compile(r"00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}")
LOCAL_HTTP = build_opener(ProxyHandler({}))


@dataclass(frozen=True)
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None = None

    @classmethod
    def start(cls, header=""):
        match = TRACEPARENT.fullmatch(header)
        if match and int(match[1], 16) and int(match[2], 16):
            return cls(match[1], uuid4().hex[:16], match[2])
        return cls(uuid4().hex, uuid4().hex[:16])

    def child(self):
        return Span(self.trace_id, uuid4().hex[:16], self.span_id)

    def header(self):
        return f"00-{self.trace_id}-{self.span_id}-01"

    def log(self, service, event, order_id):
        row = dict(
            time_ns=time.time_ns(), service=service, event=event, order_id=order_id,
            trace_id=self.trace_id, span_id=self.span_id, parent_id=self.parent_id,
        )
        line = json.dumps(row)
        if TRACE_STDOUT:
            print(line, flush=True)
        else:
            DATA.mkdir(exist_ok=True, parents=True)
            with (DATA / f"{service}.jsonl").open("ab") as handle:
                handle.write((line + "\n").encode())


class InventoryUnavailable(Exception):
    def __init__(self, status):
        self.status = status


def call(url, payload=None, headers=None, timeout=3):
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(url, data=body, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        response = LOCAL_HTTP.open(request, timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        return response.status, json.load(response)


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # Server names here are labels. Startup need not wait for reverse DNS.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def load_openapi(app_file):
    return json.loads(Path(app_file).with_name("openapi.json").read_text(encoding="utf-8"))


class Handler(BaseHTTPRequestHandler):
    openapi_document = None

    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path == "/openapi.json" and self.openapi_document is not None:
            return self.reply(200, self.openapi_document)
        self.reply(404, {"error": "not_found"})

    def reply(self, status, value):
        data = json.dumps(value).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # A lab caller can time out before the provider sends its response.
            pass

    def read_json(self, *, max_bytes=None):
        length = int(self.headers.get("Content-Length", 0))
        if length < 0 or (max_bytes is not None and length > max_bytes):
            raise ValueError("Invalid request body length")
        return json.loads(self.rfile.read(length))

    def confirm_reset(self):
        if not RESET_ENABLED:
            self.reply(403, {"error": "reset_disabled"})
            return False
        # A cross-origin HTML form cannot send application/json.
        if self.headers.get_content_type() == "application/json":
            try:
                body = self.read_json(max_bytes=1024)
                if isinstance(body, dict) and body.get("confirm") is True:
                    return True
            except ValueError:
                pass
        self.reply(400, {"error": "reset_confirmation_required"})
        return False

    def reservation_payload(self):
        try:
            body = self.read_json()
            values = {key: body[key] for key in ("order_id", "sku", "quantity")}
            if not all(isinstance(values[key], str) and values[key] for key in ("order_id", "sku")):
                raise ValueError
            if type(values["quantity"]) is not int or not 0 < values["quantity"] <= 1_000_000:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            self.reply(400, {"error": "Expected order_id, sku and a positive integer quantity"})
            return None
        return values
