"""Deployment proxy for Railway (LEGACY — kept for reference, not used by the
current production path).

The production Dockerfile now binds the application directly to 0.0.0.0:$PORT
for production (NEXUS_ENV=production, NEXUS_BIND_HOST=0.0.0.0) and no longer
requires this proxy. The proxy is superseded and is retained only as a
reference for environments that previously deployed via the proxy.
Paper-only enforcement is unaffected — this file is not used by the current
Dockerfile, railway.toml or Procfile.
"""
from __future__ import annotations

import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _forward(method, path, body, headers):
    """Forward a request to the internal server and return (status, body, headers)."""
    target_host = "127.0.0.1"
    target_port = 8000
    request_line = f"{method} {path} HTTP/1.1\r\n"
    forward_headers = ""
    for key, value in headers.items():
        if key.lower() in ("host", "connection"):
            continue
        forward_headers += f"{key}: {value}\r\n"
    forward_headers += f"Host: {target_host}:{target_port}\r\n"
    forward_headers += "Connection: close\r\n"
    message = (request_line + forward_headers + "\r\n").encode()
    if body:
        message += body
    with socket.create_connection((target_host, target_port), timeout=10) as sock:
        sock.sendall(message)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    raw = b"".join(chunks)
    # Split status line from rest
    header_end = raw.find(b"\r\n\r\n")
    if header_end == -1:
        return 502, b"bad upstream response", {}
    head = raw[:header_end].decode(errors="replace")
    body = raw[header_end + 4:]
    status_line = head.split("\r\n", 1)[0]
    try:
        status = int(status_line.split(" ")[1])
    except (ValueError, IndexError):
        status = 502
    resp_headers = {}
    for line in head.split("\r\n")[1:]:
        if ": " in line:
            k, v = line.split(": ", 1)
            resp_headers[k] = v
    return status, body, resp_headers


class ProxyHandler(BaseHTTPRequestHandler):
    def _proxy(self, method):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else None
        try:
            status, resp_body, resp_headers = _forward(
                method, self.path, body, self.headers
            )
        except (OSError, ConnectionError) as exc:
            self.send_response(502)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(f"upstream unavailable: {exc}".encode())
            return
        self.send_response(status)
        for key, value in resp_headers.items():
            if key.lower() in ("connection", "transfer-encoding"):
                continue
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(resp_body)))
        self.end_headers()
        self.wfile.write(resp_body)

    def do_GET(self):
        self._proxy("GET")

    def do_POST(self):
        self._proxy("POST")

    def do_OPTIONS(self):
        self.send_response(403)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"cross-origin requests disabled")

    def log_message(self, *args):
        pass  # keep logs clean; audit trail lives in Store


def main():
    port = int(os.environ.get("PORT", "8000"))
    host = "0.0.0.0"
    server = ThreadingHTTPServer((host, port), ProxyHandler)
    print(f"deploy proxy listening on {host}:{port} -> 127.0.0.1:8000 (paper-only)")
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
