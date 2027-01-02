"""Code Mode แบบทดลอง: AI เขียน Python สั้น ๆ เรียกหลาย tool ในคำขอเดียว.

แยกจาก /mcp ทั้งหมด: รันเป็นโปรเซสของตัวเอง ไม่ถูก import จาก main.py
และไม่อยู่ใน Docker image หรือ deploy ผลทดลองอยู่ใน README.md ข้าง ๆ.

ใช้ (ต้องลง fastmcp[code-mode] เพิ่ม):
    TRIPITAKA_BACKEND=sqlite python experiments/code_mode/server.py   # port 8765
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastmcp.experimental.transforms.code_mode import (  # noqa: E402
    CodeMode,
    GetSchemas,
    MontySandboxProvider,
)
from fastmcp.tools.base import ToolResult  # noqa: E402

MAX_TOOL_CALLS = 20
MAX_WALL_SECONDS = 30
MAX_OUTPUT_CHARS = 60_000
MAX_PARALLEL_TOOLS = 2  # prod มี 2 vCPU
MAX_PARALLEL_RUNS = 4


def failed(message: str) -> ToolResult:
    """บอกโมเดลว่าพลาดตรงไหน โดยไม่ raise.

    FastMCP เขียน exception ลง log พร้อมข้อความ ซึ่งมีคำค้นของผู้ใช้ติดมาได้ และหน้า
    /privacy/ สัญญาว่า log ไม่มีคำค้น
    """
    return ToolResult(content=message, is_error=True)


class GuardedSandbox(MontySandboxProvider):
    """เติมเพดานที่ Monty ไม่มี: เวลารวมที่นับช่วงรอ tool ด้วย, งานพร้อมกัน, ขนาดผลลัพธ์."""

    def __init__(self) -> None:
        super().__init__(
            limits={
                "max_feed_duration_secs": 2.0,
                "max_memory": 64_000_000,
                "max_recursion_depth": 200,
                "max_total_sleep_secs": 0.5,  # ค่าเริ่มต้น 10 วินาที กินคิวเปล่า ๆ
            }
        )
        self._runs = asyncio.Semaphore(MAX_PARALLEL_RUNS)
        self._tools = asyncio.Semaphore(MAX_PARALLEL_TOOLS)

    async def run(self, code, *, inputs=None, external_functions=None) -> Any:
        def gated(fn):
            async def call(*args, **kwargs):
                async with self._tools:
                    return await fn(*args, **kwargs)

            return call

        functions = {k: gated(f) for k, f in (external_functions or {}).items()}
        async with self._runs:
            try:
                async with asyncio.timeout(MAX_WALL_SECONDS):
                    result = await super().run(
                        code, inputs=inputs, external_functions=functions
                    )
            except TimeoutError:
                return failed(f"Stopped after {MAX_WALL_SECONDS} seconds.")
            except Exception as exc:
                return failed(str(exc)[:2000])
        size = len(json.dumps(result, ensure_ascii=False, default=str))
        if size > MAX_OUTPUT_CHARS:
            return failed(
                f"Result is {size:,} characters; the limit is {MAX_OUTPUT_CHARS:,}. "
                "Filter or summarise it in the code."
            )
        return result


EXECUTE_DESCRIPTION = f"""Run a short Python script that calls the Tipiṭaka tools and returns \
only what the script returns.

`await call_tool(name, params)` is the only function in scope; `return` gives the output. \
Each tool returns a dict (a tool whose result is a list returns {{"result": [...]}}). \
`asyncio.gather` works after `import asyncio`. There is no file or network access. \
Limits: {MAX_TOOL_CALLS} tool calls and {MAX_WALL_SECONDS} seconds per script. \
`get_schema` gives the parameters of each tool named in the server instructions."""


def build():
    from main import mcp

    mcp.add_transform(
        CodeMode(
            sandbox_provider=GuardedSandbox(),
            discovery_tools=[GetSchemas()],
            execute_description=EXECUTE_DESCRIPTION,
            max_tool_calls=MAX_TOOL_CALLS,
        )
    )
    return mcp


if __name__ == "__main__":
    from log_privacy import strip_client_details

    strip_client_details()
    build().run(
        transport="streamable-http",
        host="127.0.0.1",
        port=int(os.getenv("CODE_MODE_PORT", "8765")),
    )
