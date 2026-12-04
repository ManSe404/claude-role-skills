"""Run the command behind a namespace-local HTTP proxy port forwarded to one bound Unix socket."""

from __future__ import annotations

import os
import select
import socket
import socketserver
import subprocess
import sys
import threading

SOCKET = "/opt/egress.sock"


def relay(left: socket.socket, right: socket.socket) -> None:
    """Preserve half-closes, including an upstream response after the client finishes writing."""
    peers = {left: right, right: left}
    while peers:
        ready, _, _ = select.select(list(peers), [], [], 300)
        if not ready:
            return
        for src in ready:
            chunk = src.recv(65536)
            if chunk:
                peers[src].sendall(chunk)
            else:
                peers.pop(src).shutdown(socket.SHUT_WR)


class Forward(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as upstream:
            upstream.settimeout(30)
            self.request.settimeout(30)
            try:
                upstream.connect(SOCKET)
                relay(self.request, upstream)
            except OSError:
                return


def main(command: list[str]) -> int:
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Forward) as server:
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_address[1]}"
        env = dict(os.environ, HTTPS_PROXY=url, https_proxy=url, HTTP_PROXY=url, http_proxy=url)
        try:
            return subprocess.call(command, env=env)
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
