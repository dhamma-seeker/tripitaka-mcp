"""ตรวจ infra/Caddyfile: rate limit ทำงานจริง และ log ไม่มี IP, header และคำค้นของผู้ใช้
ตามที่หน้า /privacy/ สัญญาไว้.

เปิด Caddy จริงกับ infra/Caddyfile (เปลี่ยนเฉพาะพอร์ตปลายทาง) แล้วทำให้เกิดทุกกรณี
ที่ Caddy เขียน log พร้อมข้อมูลคำขอ: ผู้ใช้ตัดการเชื่อมต่อ, ปลายทางล่ม, เกิน rate limit.

ใช้ (ต้องมี Docker):
    python3 scripts/test_log_privacy_caddy.py [image]      (ค่าเริ่มต้น tripitaka-caddy:latest)
CADDY_BIN=<ไฟล์ linux> ใช้ caddy จากไฟล์นั้นแทนตัวใน image
CADDYFILE=<ไฟล์> ทดสอบ Caddyfile อื่น
"""

from __future__ import annotations

import http.client
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGE = sys.argv[1] if len(sys.argv) > 1 else "tripitaka-caddy:latest"
CADDYFILE = Path(os.getenv("CADDYFILE", ROOT / "infra" / "Caddyfile"))
IP, IP6 = "203.0.113.77", "2001:db8::77"  # ช่วงสำหรับเอกสาร ไม่มีใครใช้จริง
TERM, AGENT = "qzprivacymarker", "qzprivacyagent"
MCP_HOST, SITE_HOST = "mcp.localhost", "site.localhost"  # .localhost: Caddy ออก cert เอง
failures: list[str] = []
peers: set[str] = set()


def check(name: str, ok: bool, detail: object = "") -> None:
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f": {detail}"))
    if not ok:
        failures.append(name)


class Upstream(BaseHTTPRequestHandler):
    """แทน mcp-server กับ reader: /mcp และ /sse เปิด stream ค้าง ที่เหลือตอบทันที."""

    def do_GET(self) -> None:  # noqa: N802
        peers.add(self.headers.get("X-Forwarded-For", ""))
        self.send_response(200)
        if self.path.startswith(("/mcp", "/sse")):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            try:
                for _ in range(100):
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    time.sleep(0.1)
            except OSError:
                pass
        else:
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

    def do_POST(self) -> None:  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args: object) -> None:
        pass


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TLS(http.client.HTTPSConnection):
    """ต่อไปที่เครื่องนี้ แต่บอก Caddy (SNI) ว่าต้องการ site ไหน."""

    def __init__(self, site: str, port: int) -> None:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        super().__init__(site, port, context=ctx, timeout=10)

    def connect(self) -> None:
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=10)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def request(port: int, site: str, path: str, ip: str = IP, abort: bool = False) -> int:
    conn = TLS(site, port)
    try:
        conn.request("GET", path, headers={
            "Host": site, "CF-Connecting-IP": ip, "X-Forwarded-For": ip, "User-Agent": AGENT,
            "CF-IPCountry": "QZ", "Mcp-Session-Id": "qzprivacysession", "Referer": f"https://x/{TERM}",
        })
        response = conn.getresponse()
        if abort:
            response.read(8)  # stream เริ่มแล้ว จึงตัดสาย
        else:
            response.read()
        return response.status
    finally:
        conn.close()


def burst(port: int, path: str, ips: list[str], method: str = "POST") -> list[tuple[int, dict[str, str]]]:
    """ส่งคำขอต่อกันบนการเชื่อมต่อเดียว คืน (status, headers) ของแต่ละคำขอ."""
    conn, out = TLS(MCP_HOST, port), []
    for ip in ips:
        conn.request(method, path, body=b"{}", headers={
            "Host": MCP_HOST, "CF-Connecting-IP": ip, "User-Agent": AGENT,
            "Origin": "https://dhamma-seeker.github.io",
        })
        response = conn.getresponse()
        response.read()
        out.append((response.status, {k.lower(): v for k, v in response.getheaders()}))
    conn.close()
    return out


def check_mcp_limit(port: int) -> None:
    """150 ครั้งใน 10 วินาทีต่อผู้เรียก นับรวมทุก path ที่ไปถึง MCP server."""
    a, b = "203.0.113.10", "203.0.113.11"
    answers = burst(port, f"/mcp?q={TERM}", [a] * 160)
    codes = [c for c, _ in answers]
    check("mcp: 150 requests pass, then 429", codes == [200] * 150 + [429] * 10,
          {c: codes.count(c) for c in set(codes)})
    headers = answers[-1][1]
    check("mcp: 429 has Retry-After", headers.get("retry-after", "").isdigit(), headers)
    check("mcp: a browser app can read the 429", "access-control-allow-origin" in headers, headers)
    for path in ("/messages/", "/other"):
        code = burst(port, path, [a])[0][0]
        check(f"mcp: {path} counts towards the same limit", code == 429, code)
    check("mcp: preflight is not limited", burst(port, "/mcp", [a], "OPTIONS")[0][0] == 204)
    check("mcp: another caller is not affected", burst(port, "/mcp", [b])[0][0] == 200)
    # ผู้ใช้ IPv6 หนึ่งรายได้ทั้ง /64 จึงต้องนับทั้ง /64 เป็นคนเดียว
    codes = [c for c, _ in burst(port, "/mcp", [f"2001:db8:1:1::{i:x}" for i in range(160)])]
    check("mcp: an IPv6 /64 counts as one caller", codes.count(429) == 10, codes.count(429))
    check("mcp: another /64 is not affected", burst(port, "/mcp", ["2001:db8:1:2::1"])[0][0] == 200)


def main() -> None:
    upstream = ThreadingHTTPServer(("0.0.0.0", 0), Upstream)
    upstream.daemon_threads = True
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    live, dead, port = upstream.server_port, free_port(), free_port()
    # mcp-server (sse) กับ mcp-server-http ใช้พอร์ตปลายทางเดียวกัน reader ก็ใช้ได้
    conf = re.sub(r"(reverse_proxy [a-z-]+):\d+", rf"\1:{live}", CADDYFILE.read_text())
    # ปลายทางที่ล่มอยู่ที่ loopback ของ container: log แสดงที่อยู่ปลายทางตามปกติ และบน
    # Linux ที่อยู่ของเครื่องนี้คือที่อยู่ผู้เรียกด้วย จึงต้องไม่ใช้ร่วมกัน
    conf += f"\ndown.localhost {{\n    reverse_proxy 127.0.0.1:{dead}\n}}\n"

    name = f"caddy-log-privacy-{os.getpid()}"
    with tempfile.TemporaryDirectory(dir=os.getenv("RUNNER_TEMP")) as tmp:
        (Path(tmp) / "Caddyfile").write_text(conf)
        cmd = ["docker", "run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:443",
               "-v", f"{tmp}/Caddyfile:/etc/caddy/Caddyfile:ro",
               "-e", f"TRIPITAKA_DOMAIN={MCP_HOST}", "-e", f"TRIPITAKA_APEX_DOMAIN={SITE_HOST}"]
        for alias in ("mcp-server", "mcp-server-http", "reader"):
            cmd += ["--add-host", f"{alias}:host-gateway"]
        caddy = "caddy"
        if binary := os.getenv("CADDY_BIN"):
            # คัดลอกก่อนรัน: Docker Desktop บน Mac รันไฟล์จาก bind mount ตรง ๆ ไม่ได้
            cmd += ["-v", f"{binary}:/mnt/caddy:ro", "--tmpfs", "/opt/bin:exec"]
            caddy = "cp /mnt/caddy /opt/bin/caddy && /opt/bin/caddy"
        cmd += [IMAGE, "sh", "-c", f"{caddy} run --config /etc/caddy/Caddyfile --adapter caddyfile"]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    if request(port, MCP_HOST, "/health") == 200:
                        break
                except OSError:
                    time.sleep(0.25)
            else:
                logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
                sys.exit(f"Caddy did not start:\n{(logs.stdout + logs.stderr)[-1500:]}")
            for path in ("/mcp", "/sse"):
                for ip in (IP, IP6):
                    request(port, MCP_HOST, f"{path}?q={TERM}", ip, abort=True)
            codes = [request(port, SITE_HOST, f"/read/embed/define?term={TERM}") for _ in range(25)]
            check("embed rate limit still answers 429", 429 in codes, codes)
            check_mcp_limit(port)
            down = request(port, "down.localhost", f"/read/search?q={TERM}")
            check("dead upstream answers 502", down == 502, down)
            time.sleep(1.5)
        finally:
            done = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
            subprocess.run(["docker", "rm", "-f", "-v", name], stdout=subprocess.DEVNULL)
            upstream.shutdown()
    text = done.stdout + done.stderr

    rows = [json.loads(ln) for ln in text.splitlines() if ln.startswith("{")]
    with_request = [r for r in rows if "request" in r]
    # ถ้าไม่มีบรรทัดเหล่านี้ การไม่เจอ IP ก็ไม่ได้พิสูจน์อะไร
    for what, found in (
        ("cut-off streams", any("aborting" in r["msg"] and r["request"]["uri"] == "/mcp" for r in with_request)),
        ("dead upstream", any(r.get("status") == 502 and r["request"]["uri"] == "/read/search" for r in with_request)),
    ):
        check(f"log still shows {what}, with the path", found, text[-1200:])

    peers.discard("")
    check("upstream saw the caller's address", bool(peers), peers)
    secrets = {"IPv4": "203.0.113.", "IPv6": "2001:db8", "search text": TERM, "user agent": AGENT,
               "session id": "qzprivacysession", "country": '"QZ"'}
    secrets |= {f"peer address {i}": p for i, p in enumerate(sorted(peers))}
    for label, secret in secrets.items():
        lines = [ln[:400] for ln in text.splitlines() if secret in ln]
        check(f"no {label} in log", not lines, lines[:2])

    print(f"\n❌ {len(failures)} failed" if failures else "\n✅ all passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
