"""Host-side CONNECT policy. Resolve here and dial the vetted numeric address once."""

from __future__ import annotations

import ipaddress
import re
import socket
import socketserver
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from code_eval_forward import relay

# https://code.claude.com/docs/en/network-config#network-access-requirements
ALLOWED_HOSTS = ("api.anthropic.com", "platform.claude.com")
Audit = list[dict[str, str]]
Resolve = Callable[[str], list[str]]
Dial = Callable[[str], socket.socket]


def resolve(host: str) -> list[str]:
    return list(dict.fromkeys(str(a[4][0]) for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))


def public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local)


def dial(address: str) -> socket.socket:
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    connection = socket.socket(family, socket.SOCK_STREAM)
    try:
        connection.settimeout(15)
        connection.connect((address, 443))
        return connection
    except OSError:
        connection.close()
        raise


def connect(client: socket.socket, audit: Audit, lookup: Resolve, open_ip: Dial) -> None:
    event = {"authority": "", "decision": "refused", "reason": "invalid CONNECT request"}
    audit.append(event)
    client.settimeout(15)
    try:
        data = bytearray()
        while b"\r\n\r\n" not in data:
            chunk = client.recv(8192 - len(data))
            if not chunk:
                raise ValueError
            data.extend(chunk)
        header, payload = data.split(b"\r\n\r\n", 1)
        line = header.split(b"\r\n", 1)[0]
        # Only log a host:port. A malformed request or an Authorization header can contain credentials.
        match = re.fullmatch(rb"([A-Z]+) ([a-zA-Z0-9.\[\]:-]{1,260}) HTTP/1\.[01]", line)
        if not match:
            raise ValueError
        method, raw = match.groups()
        event["authority"] = raw.decode("ascii").lower()
        host, _, port = event["authority"].rpartition(":")
        if method != b"CONNECT" or port != "443" or host not in ALLOWED_HOSTS:
            event["reason"] = "destination or method denied"
            raise ValueError
        event["reason"] = "DNS lookup failed"
        addresses = lookup(host)
        if not addresses or not all(public(ip) for ip in addresses):
            event["reason"] = "non-public DNS answer"
            raise ValueError
        event["reason"] = "connection failed"
        for address in addresses:
            try:
                upstream = open_ip(address)
                break
            except OSError:
                continue
        else:
            raise ValueError
        with upstream:
            event.update(decision="allowed", address=address, reason="connected")
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            if payload:
                upstream.sendall(payload)
            relay(client, upstream)
    except (OSError, ValueError):
        if event["decision"] == "refused":
            with suppress(OSError):
                client.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")


@contextmanager
def proxy(audit: Audit, *, lookup: Resolve = resolve, open_ip: Dial = dial) -> Iterator[Path]:
    class Handler(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            connect(self.request, audit, lookup, open_ip)

    with tempfile.TemporaryDirectory(prefix="code-egress-") as tmp:
        path = Path(tmp) / "proxy.sock"
        with socketserver.ThreadingUnixStreamServer(str(path), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield path
            finally:
                server.shutdown()
                thread.join()
