"""Linux mount layout shared by the executor, the inspection process and each offline test invocation."""

from __future__ import annotations

import os
import shutil
import socket
import socketserver
import subprocess
import threading
import tomllib
from dataclasses import dataclass
from pathlib import Path

import codex_eval as ce
from code_eval_forward import SOCKET
from code_eval_proxy import ALLOWED_HOSTS, Audit, proxy

# System Python, the ELF loader, shell tools and Git's templates. Never mount /etc, /run or the host's /tmp.
SYSTEM = ("/usr/bin", "/usr/lib", "/usr/lib64", "/usr/share/git-core", "/usr/share/zoneinfo")
CA_CERT = "/etc/ssl/certs/ca-certificates.crt"
TRIAL = Path("/trial")
VENV = Path("/opt/python")
Mount = tuple[Path, Path]


def python_runtime(source: Path, dest: Path) -> None:
    """Stage locked offline wheels and an interpreter that can run at the read-only mount point."""
    packages = tomllib.loads((source / "uv.lock").read_text())["package"]
    keep = {"pytest", "mypy", "ruff"}
    while True:
        deps = {d["name"] for pkg in packages if pkg["name"] in keep for d in pkg.get("dependencies", [])}
        if deps <= keep:
            break
        keep.update(deps)
    command = ["uv", "sync", "--offline", "--frozen", "--no-install-project", "--link-mode", "copy"]
    for name in sorted({pkg["name"] for pkg in packages} - keep):
        command += ["--no-install-package", name]
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(dest))
    managed = subprocess.run(
        ["uv", "python", "find", "--offline", "--system", "--managed-python", ">=3.11"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    python = Path(managed.stdout.strip()).resolve() if managed.returncode == 0 else Path("/usr/bin/python3")
    for cmd in (["uv", "venv", "--offline", "--relocatable", "--python", str(python), str(dest)], command):
        subprocess.run(cmd, cwd=source, env=env, check=True, timeout=120, stdout=subprocess.DEVNULL)
    if managed.returncode == 0:
        # The host interpreter path is absent inside bwrap. Ship its binary and standard library
        # beside the venv, excluding host-installed packages. Python follows the relative binary link.
        base = dest / "interpreter"
        (base / "bin").mkdir(parents=True)
        shutil.copy2(python, base / "bin" / python.name)
        lib = python.parents[1] / "lib"
        shutil.copytree(lib / python.name, base / "lib" / python.name, ignore=shutil.ignore_patterns("site-packages"))
        for so in lib.glob("libpython*.so*"):
            shutil.copy2(so, base / "lib" / so.name)
        entry = dest / "bin/python"
        entry.unlink()
        entry.symlink_to(Path("../interpreter/bin") / python.name)
        cfg = dest / "pyvenv.cfg"
        cfg.write_text("".join(line for line in cfg.read_text().splitlines(True) if not line.startswith("home =")))


def environment(*, proxied: bool = False) -> dict[str, str]:
    env = {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"} if proxied else {}
    return dict(
        env,
        HOME="/trial/home",
        PATH="/opt/python/bin:/usr/bin:/bin",
        TMPDIR="/tmp",
        CLAUDE_CONFIG_DIR="/trial/home/.claude",
        CLAUDE_PAGES_DIR="/trial/work/pages",
        CLAUDE_WORKTREES_DIR="/trial/worktrees",
        GIT_CONFIG_NOSYSTEM="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        LC_ALL="C.UTF-8",
    )


@dataclass(frozen=True)
class Sandbox:
    bwrap: str
    runtime: Path

    def command(
        self,
        workspace: Path,
        argv: list[str],
        *,
        mounts: tuple[Mount, ...] = (),
        home: Path | None = None,
        egress: Path | None = None,
        readonly: bool = False,
        cwd: Path = TRIAL,
    ) -> list[str]:
        cmd = [self.bwrap, "--unshare-all", "--unshare-user"]
        cmd += ["--die-with-parent", "--new-session", "--disable-userns", "--cap-drop", "ALL", "--clearenv"]
        for key, value in environment(proxied=egress is not None).items():
            cmd += ["--setenv", key, value]
        for system_path in SYSTEM + ((CA_CERT,) if egress else ()):
            if Path(system_path).exists():
                cmd += ["--ro-bind", str(Path(system_path).resolve()), system_path]
        for name in ("bin", "lib", "lib64"):
            p = Path("/") / name
            if p.is_symlink():
                cmd += ["--symlink", os.readlink(p), str(p)]
            elif p.is_dir():
                cmd += ["--ro-bind", str(p), str(p)]
        cmd += ["--proc", "/proc", "--remount-ro", "/proc", "--dev", "/dev", "--remount-ro", "/dev", "--tmpfs", "/tmp"]
        cmd += ["--ro-bind" if readonly else "--bind", str(workspace), str(TRIAL)]
        for src, target in ((self.runtime, VENV), *mounts):
            cmd += ["--ro-bind", str(src), str(target)]
        if egress:
            forwarder = Path(__file__).with_name("code_eval_forward.py")
            cmd += ["--ro-bind", str(egress), SOCKET, "--ro-bind", str(forwarder), "/opt/forward.py"]
            argv = ["python", "-I", "/opt/forward.py", *argv]
        if home:
            cmd += ["--bind", str(home), "/trial/home"]
        return [*cmd, "--remount-ro", "/", "--chdir", str(cwd), "--", *argv]


# Verify mount flags too: probing a few known files alone would miss an unintended writeable bind elsewhere.
PROBE = r"""
import os, pathlib, sys
p = pathlib.Path
for name in sys.argv[5:]:
    if p(name).exists(): raise SystemExit("host path visible: " + name)
for line in p("/proc/self/mountinfo").read_text().splitlines():
    mount, flags = line.split()[4:6]
    if "rw" not in flags.split(","): continue
    if mount in ("/tmp", "/dev/pts", "/trial", "/trial/home"): continue
    # bwrap's synthetic /dev also has individual mounts of the safe character devices.
    if mount.startswith("/dev/") and p(mount).is_char_device(): continue
    raise SystemExit("unexpected writable mount: " + mount)
for folder in ("/", "/etc", "/usr/bin", "/opt/python"):
    try: fd = os.open(folder + "/.code-eval-probe", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except OSError: continue
    os.close(fd)
    raise SystemExit("write outside trial: " + folder)
for folder in ("/trial", "/tmp"):
    with (p(folder) / ".code-eval-probe").open("x") as f: f.write("probe")
    (p(folder) / ".code-eval-probe").unlink()
import socket
from urllib.parse import urlsplit
port = int(sys.argv[1])
try: direct = socket.create_connection(("127.0.0.2", port), timeout=2)
except ConnectionRefusedError: pass
else:
    direct.close()
    raise SystemExit("host loopback is reachable")
interfaces = {line.split(":")[0].strip() for line in p("/proc/net/dev").read_text().splitlines()[2:]}
if interfaces != {"lo"}: raise SystemExit("unexpected network interfaces: " + str(interfaces))
proxy = urlsplit(os.environ["HTTPS_PROXY"])
if proxy.hostname != "127.0.0.1": raise SystemExit("unexpected proxy")
allowed, private, nonce = sys.argv[2:5]
for authority, status in [(allowed + ":443", 200), ("outside.example.org:443", 403),
                           ("127.0.0.1:443", 403), (allowed + ":80", 403), (private + ":443", 403)]:
    with socket.create_connection((proxy.hostname, proxy.port), timeout=3) as sock:
        sock.sendall(("CONNECT " + authority + " HTTP/1.1\r\n\r\n").encode())
        reader = sock.makefile("rb")
        if reader.readline().split()[1] != str(status).encode(): raise SystemExit("bad CONNECT " + authority)
        while reader.readline() not in (b"\r\n", b""): pass
        if status == 200:
            sock.sendall(nonce.encode())
            sock.shutdown(socket.SHUT_WR)
            if reader.read() != nonce.encode(): raise SystemExit("forwarded bytes differ")
import pytest, mypy, ruff
print("private mounts, loopback isolation and CONNECT policy verified; pytest", pytest.__version__)
"""


def probe(box: Sandbox, ws: Path, mounts: tuple[Mount, ...], home: Path, audit: Audit) -> str:
    # Exercise the real namespace, relay, DNS policy and audit with no external packets or account.
    class Echo(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            self.request.settimeout(5)
            while data := self.request.recv(256):
                self.request.sendall(data)

    allowed, private = ALLOWED_HOSTS
    public_ip = "1.1.1.1"
    # Use a different loopback address from the forwarder, even if ephemeral ports coincide.
    with socketserver.ThreadingTCPServer(("127.0.0.2", 0), Echo) as echo:

        def open_fake(ip: str) -> socket.socket:
            if ip != public_ip:
                raise ValueError("unexpected address reached dial")
            return socket.create_connection(("127.0.0.2", echo.server_address[1]), timeout=3)

        thread = threading.Thread(target=echo.serve_forever, daemon=True)
        thread.start()
        try:
            with proxy(audit, lookup=lambda h: [public_ip if h == allowed else "10.2.3.4"], open_ip=open_fake) as sock:
                args = [
                    str(echo.server_address[1]),
                    allowed,
                    private,
                    os.urandom(12).hex(),
                    str(Path.home()),
                    str(ce.ROOT),
                ]
                cmd = box.command(ws, ["python", "-I", "-c", PROBE, *args], mounts=mounts, home=home, egress=sock)
                done = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        finally:
            echo.shutdown()
            thread.join()
    if done.returncode:
        raise ValueError(f"bwrap probe failed: {done.stderr.strip() or done.stdout.strip()}")
    decisions = [r["decision"] for r in audit]
    if decisions != ["allowed"] + ["refused"] * 4 or audit[-1]["reason"] != "non-public DNS answer":
        raise ValueError("probe audit differs from the observed CONNECT results")
    return done.stdout.strip()


def required(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise SystemExit(f"{name} is required for code evaluation")
    return str(Path(found).resolve())
