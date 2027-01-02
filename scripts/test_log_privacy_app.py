"""ตรวจว่า log ของแอปไม่มี IP และคำค้นของผู้ใช้ ตามที่หน้า /privacy/ สัญญาไว้.

เปิดแอปจริงทั้งสามแบบ (reader, MCP streamable-http, MCP sse) กับฐาน SQLite เปล่า
ส่งคำขอที่มี IP และคำค้นปลอม แล้วค้นหาของปลอมนั้นใน log.

ไม่ครอบคลุม: คำค้นใน log ของ Postgres เมื่อคำสั่งเกิด error ซึ่งเก็บไว้โดยตั้งใจ.

ใช้: .venv/bin/python scripts/test_log_privacy_app.py
"""

from __future__ import annotations

import asyncio
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastmcp import Client  # noqa: E402
from fastmcp.client.transports import SSETransport, StreamableHttpTransport  # noqa: E402

from db import sqlite_schema  # noqa: E402

IP = "203.0.113.77"  # ช่วงสำหรับเอกสาร ไม่มีใครใช้จริง
TERM = "qzprivacymarker"
HEADERS = {"X-Forwarded-For": IP, "X-Real-IP": IP, "CF-Connecting-IP": IP}
failures: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f": {detail}"))
    if not ok:
        failures.append(name)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url: str) -> None:
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20).read()
    except urllib.error.HTTPError:
        pass  # ฐานเปล่า บางหน้าตอบ 404/500 ได้ ที่ตรวจคือ log


def websocket(port: int, path: str) -> None:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(
            f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
            f"Sec-WebSocket-Version: 13\r\nX-Forwarded-For: {IP}\r\n\r\n".encode()
        )
        s.recv(1024)


async def call_tools(transport) -> None:
    async with Client(transport) as client:
        for tool, args in (
            ("search_by_keyword", {"keyword": TERM}),
            ("survey_corpus", {"query": TERM}),
            ("verify_quote", {"text": f"{TERM} {TERM}"}),
            ("get_word_definition", {"word": TERM}),
        ):
            await client.call_tool(tool, args, raise_on_error=False)


def run(name: str, cmd: list[str], env: dict[str, str], port: int, drive, expect: str) -> None:
    with tempfile.TemporaryFile("w+") as log:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(240):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=1).close()
                    break
                except OSError:
                    if proc.poll() is not None:
                        break
                    time.sleep(0.25)
            drive()
            time.sleep(0.5)
        except Exception as e:  # noqa: BLE001
            check(f"{name}: requests sent", False, repr(e))
        finally:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        log.seek(0)
        text = log.read()
    # ถ้าไม่มีบรรทัดของคำขอเลย การไม่เจอ IP ก็ไม่ได้พิสูจน์อะไร
    check(f"{name}: log has the requests", expect in text, text[-800:])
    # peer: รูปแบบของ uvicorn คือ `127.0.0.1:5123 - "GET ...` (banner ก็มี 127.0.0.1)
    peer = r'127\.0\.0\.1:\d+ - "'
    for label, secret in (("IP", re.escape(IP)), ("peer address", peer), ("search text", TERM)):
        lines = [ln for ln in text.splitlines() if re.search(secret, ln)]
        check(f"{name}: no {label} in log", not lines, lines[:3])


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "empty.db"
        con = sqlite3.connect(db)
        sqlite_schema.create_sqlite_tables(con)
        con.commit()
        con.close()
        base = {
            **os.environ,
            "TRIPITAKA_BACKEND": "sqlite",
            "TRIPITAKA_DB_PATH": str(db),
            "TRIPITAKA_SKIP_MIGRATIONS": "1",
            "MCP_HOST": "127.0.0.1",
            "PYTHONUNBUFFERED": "1",
            # reader ใช้ Postgres เท่านั้น: ชี้ไปพอร์ตที่ไม่มีใครฟัง ให้ error เร็ว
            "DATABASE_URL": "postgresql://x:x@127.0.0.1:1/x",
        }

        port = free_port()

        def reader() -> None:
            get(f"http://127.0.0.1:{port}/read/healthz?q={TERM}")
            get(f"http://127.0.0.1:{port}/read/search?q={TERM}")
            get(f"http://127.0.0.1:{port}/read/embed/define?term={TERM}")
            websocket(port, f"/read/ws?q={TERM}")

        # คำสั่งเดียวกับ docker-compose.prod.yml
        run("reader", [sys.executable, "-m", "uvicorn", "reader.app:app", "--host", "127.0.0.1",
                       "--port", str(port), "--proxy-headers", "--forwarded-allow-ips", "*"],
            base, port, reader, '"GET /read/search HTTP')

        for name, transport, path, line in (
            ("mcp http", "streamable-http", "/mcp", '"POST /mcp HTTP'),
            ("mcp sse", "sse", "/sse", '"POST /messages/ HTTP'),
        ):
            port = free_port()
            url = f"http://127.0.0.1:{port}{path}?q={TERM}"
            cls = SSETransport if transport == "sse" else StreamableHttpTransport
            run(name, [sys.executable, "main.py"],
                {**base, "MCP_TRANSPORT": transport, "MCP_PORT": str(port)}, port,
                lambda: asyncio.run(call_tools(cls(url, headers=HEADERS))), line)

    print(f"\n❌ {len(failures)} failed" if failures else "\n✅ all passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
