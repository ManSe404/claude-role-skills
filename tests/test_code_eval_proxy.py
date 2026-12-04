"""Exercise the production CONNECT parser, address checks and duplex relay without Internet access."""

import errno
import socket
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from code_eval_proxy import ALLOWED_HOSTS, connect, proxy


class Stream:
    """In-memory full-duplex stream. The namespace tests repeat the exchange on TCP and Unix sockets."""

    def __init__(self, *incoming):
        self.incoming = list(incoming)
        self.sent = bytearray()
        self.write_closed = False

    def settimeout(self, timeout):
        pass

    def recv(self, limit):
        data = self.incoming.pop(0) if self.incoming else b""
        assert len(data) <= limit
        return data

    def sendall(self, data):
        assert not self.write_closed
        self.sent.extend(data)

    def shutdown(self, direction):
        assert direction == socket.SHUT_WR
        self.write_closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


@pytest.mark.parametrize("host", ALLOWED_HOSTS)
def test_allowed_tunnel_pins_the_resolved_address_and_forwards_bytes(host, monkeypatch):
    audit = []
    resolved, dialed = [], []
    client = Stream(f"CONNECT {host}:443 HTTP/1.1\r\n".encode(), b"Authorization: private\r\n\r\na", b"b")
    upstream = Stream(b"reply")

    def lookup(name):
        resolved.append(name)
        return ["1.1.1.1"]

    def dial(ip):
        dialed.append(ip)
        return upstream

    monkeypatch.setattr("code_eval_forward.select.select", lambda readers, *_: (readers, [], []))
    connect(client, audit, lookup, dial)
    assert upstream.sent == b"ab" and client.sent == b"HTTP/1.1 200 Connection Established\r\n\r\nreply"
    assert client.write_closed and upstream.write_closed
    assert resolved == [host] and dialed == ["1.1.1.1"]
    assert audit == [{"authority": f"{host}:443", "decision": "allowed", "reason": "connected", "address": "1.1.1.1"}]


@pytest.mark.parametrize(
    "target",
    [
        "CONNECT repository.example.org:443",
        "CONNECT 1.1.1.1:443",
        "CONNECT [::1]:443",
        f"CONNECT {ALLOWED_HOSTS[0]}:80",
        f"GET {ALLOWED_HOSTS[0]}:443",
        f"CONNECT {ALLOWED_HOSTS[0]}.example.org:443",
    ],
)
def test_denied_authority_never_resolves_or_dials(target):
    audit = []
    client = Stream(f"{target} HTTP/1.1\r\n\r\n".encode())
    connect(client, audit, pytest.fail, pytest.fail)
    assert b"403" in client.sent
    assert audit == [{"authority": target.split()[1], "decision": "refused", "reason": "destination or method denied"}]


@pytest.mark.parametrize("bad", ["10.12.3.4", "127.0.0.2", "169.254.0.1", "192.168.4.2", "fd12::1", "::1", "fe80::1"])
def test_any_nonpublic_dns_answer_refuses_the_entire_request(bad):
    audit = []
    client = Stream(f"CONNECT {ALLOWED_HOSTS[1]}:443 HTTP/1.1\r\n\r\n".encode())
    connect(client, audit, lambda _: ["1.1.1.1", bad], pytest.fail)
    assert b"403" in client.sent
    assert audit[0]["reason"] == "non-public DNS answer" and audit[0]["decision"] == "refused"


def test_invalid_request_is_audited_without_header_contents():
    audit = []
    client = Stream(b"GET https://example.org/?token=sensitive HTTP/1.0\r\n\r\n")
    connect(client, audit, pytest.fail, pytest.fail)
    assert b"403" in client.sent
    assert audit == [{"authority": "", "decision": "refused", "reason": "invalid CONNECT request"}]


def test_unix_listener_with_local_upstream():
    """Exercise the real host transport even on CI hosts that allow local sockets but lack bwrap."""
    try:
        listener = socket.create_server(("127.0.0.1", 0))
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EPERM):
            pytest.skip(f"host TCP listener denied: {exc}")
        raise
    with listener, ThreadPoolExecutor(1) as pool:
        listener.settimeout(5)

        def echo():
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(5)
                with peer.makefile("rb") as stream:
                    data = stream.read()
                peer.sendall(data)

        def open_fake(ip):
            assert ip == "1.1.1.1"
            return socket.create_connection(listener.getsockname(), timeout=3)

        audit = []
        with proxy(audit, lookup=lambda _: ["1.1.1.1"], open_ip=open_fake) as path:
            task = pool.submit(echo)
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(5)
                client.connect(str(path))
                client.sendall(f"CONNECT {ALLOWED_HOSTS[1]}:443 HTTP/1.1\r\n\r\nround trip".encode())
                client.shutdown(socket.SHUT_WR)
                with client.makefile("rb") as stream:
                    assert stream.read() == b"HTTP/1.1 200 Connection Established\r\n\r\nround trip"
            task.result(timeout=5)
        assert audit[0]["decision"] == "allowed"
