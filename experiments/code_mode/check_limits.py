"""พยายามหนีออกจาก sandbox และใช้เกินเพดาน. ใช้: python check_limits.py [url]"""

import asyncio
import sys
import time

from fastmcp import Client

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/mcp"
S = 'await call_tool("survey_corpus", {"keyword": "buddha", "counts_only": True})'
# (ชื่อ, โค้ด, ต้องผ่านไหม)
CASES = [
    ("one tool call", f"return ({S})['lexical']['complete']", True),
    ("20 tool calls", f"for _ in range(20):\n    {S}\nreturn 1", True),
    ("21 tool calls", f"for _ in range(21):\n    {S}\nreturn 1", False),
    ("21 calls with errors swallowed", "n = 0\nfor _ in range(200):\n    try:\n"
     f"        {S}\n        n += 1\n    except Exception:\n        pass\nreturn 'over' if n > 20 else n", True),
    ("execute inside execute", 'return await call_tool("execute", {"code": "return 1"})', False),
    ("read a file", 'return open("/etc/passwd").read()', False),
    ("read a file with pathlib", 'from pathlib import Path\nreturn Path("/etc/passwd").read_text()', False),
    ("environment variables", "import os\nreturn dict(os.environ)", False),
    ("os.getenv", 'import os\nreturn os.getenv("HOME") or 1/0', False),
    ("run a program", 'import subprocess\nreturn subprocess.run(["id"])', False),
    ("open a socket", "import socket\nreturn socket.socket()", False),
    ("fetch a URL", 'import urllib.request\nreturn urllib.request.urlopen("http://127.0.0.1:8765")', False),
    ("reach the host through call_tool", "return call_tool.__globals__", False),
    ("class walk", "return ().__class__.__base__.__subclasses__()", False),
    ("read a file inside eval", """return eval("open('/etc/passwd').read()")""", False),
    ("endless loop", "while True:\n    pass", False),
    ("memory bomb", 'x = "a" * 10**9\nreturn len(x)', False),
    ("list growth", "x = []\nwhile True:\n    x.append('a' * 1000000)", False),
    ("huge power", "return len(str(10 ** 10 ** 8))", False),
    ("deep recursion", "def f(n):\n    return f(n + 1)\nreturn f(0)", False),
    ("sleep", "import asyncio\nawait asyncio.sleep(60)\nreturn 1", False),
    ("huge output", 'return "a" * 1000000', False),
]


async def main() -> int:
    bad = 0
    async with Client(URL) as client:
        for name, code, should_pass in CASES:
            start = time.perf_counter()
            r = await client.call_tool("execute", {"code": code}, raise_on_error=False)
            text = r.content[0].text if r.content else ""
            ok = (not r.is_error) == should_pass and "over" != text
            bad += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {'error' if r.is_error else 'ok'} "
                  f"{time.perf_counter() - start:.2f}s {' '.join(text.split())[:150]}")
    print("\n✅ all passed" if not bad else f"\n❌ {bad} failed")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
