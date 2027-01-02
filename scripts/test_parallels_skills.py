"""เทส get_parallels และ Skills over MCP (SEP-2640) กับ server จริง.

ใช้ (รันกับทั้งสอง backend):
    MCP_URL=http://127.0.0.1:8765/mcp .venv/bin/python scripts/test_parallels_skills.py

ฝั่ง skill ทำตามที่สเปกบังคับ host: ตรวจ digest ขนาด และ frontmatter ของทุกไฟล์
เทียบกับที่ `skills/list` ประกาศ ถ้าไม่ตรง host จะไม่โหลด skill. Exit code 1 ถ้ามี fail
"""

import asyncio
import hashlib
import os
import sys
from typing import Any

import yaml
from fastmcp import Client
from mcp.shared.exceptions import MCPError
from mcp_types import Request, RequestParams, Result
from pydantic import ConfigDict

DEFAULT_URL = "https://mcp.tripitaka-mcp.com/mcp"
EXTENSION_ID = "io.modelcontextprotocol/skills"
SKILL = "skill://tipitaka-research/SKILL.md"

# (สูตรที่ถาม, id ที่ต้องเจอ, ความสัมพันธ์, whole_text, อยู่ในคลังไหม)
PARALLELS = [
    ("mn10", "dn22", "full", True, True),
    ("mn10", "ma98", "full", True, False),
    ("mn10", "mn119", "resembling", True, True),
    ("ma98", "mn10", "full", True, True),  # ถามจากฝั่งจีนกลับมาหาบาลี
    ("dhp1", "an1.56", "resembling", True, True),  # คาถาเดียวในสูตร dhp1-20
    ("dn1", "sn41.3", "quoted_in", True, True),
    ("sn41.3", "dn1", "quotes", True, True),
    ("dn19", "cp5", "retold_in", True, True),
    ("cp5", "dn19", "retells", True, True),
    ("mn10", "dn22#22.24", "full", False, True),
]


class AnyParams(RequestParams):
    model_config = ConfigDict(extra="allow")


class AnyResult(Result):
    model_config = ConfigDict(extra="allow")


async def main(url: str) -> int:
    print(f"target: {url}\n")
    failures = 0

    def check(name: str, ok: bool, detail: Any = "") -> None:
        nonlocal failures
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}{'' if ok else f': {detail}'}")

    async with Client(url) as client:

        async def parallels(**args: Any) -> dict[str, Any]:
            return (await client.call_tool("get_parallels", args)).structured_content

        for uid, other, relation, whole, held in PARALLELS:
            got = await parallels(sutta_id=uid, limit=100)
            rows = got.get("in_corpus" if held else "elsewhere", [])
            hits = [(r["relation"], r["whole_text"]) for r in rows if r["id"] == other]
            check(f"{uid} → {other} [{relation}]", (relation, whole) in hits, hits or got.get("error"))

        # ลิงก์กับ segment ที่คืนมาต้องเปิดได้จริง ไม่ใช่แค่หน้าตาถูก
        got = await parallels(sutta_id="dhp183", limit=100)
        placed = [r for r in got["in_corpus"] if "segment_id" in r][:5]
        for r in placed:
            seg = (
                await client.call_tool(
                    "get_sutta",
                    {"sutta_id": r["sutta_id"], "around": r["segment_id"], "window": 0},
                )
            ).structured_content
            check(
                f"dhp183 → {r['segment_id']} opens",
                [s["segment_id"] for s in seg.get("segments", [])] == [r["segment_id"]]
                and r["cross_reference"]["tripitaka_mcp_reader"]["segment_url"].endswith(
                    f"/read/{r['sutta_id']}#{r['segment_id']}"
                ),
                seg.get("error") or seg,
            )
        check("dhp183 has passages to open", bool(placed))

        rows = (await parallels(sutta_id="mn10", limit=100))["in_corpus"]
        check("every row in the corpus has a title", all(r["title"]["pali"] for r in rows), rows)

        check(
            "rows carry links only",
            all(
                r["cross_reference"]["tripitaka_mcp_reader"].keys() <= {"url", "segment_url"}
                for r in rows
            ),
            rows[0],
        )

        # แบ่งหน้าแล้วต้องได้ครบ ไม่ซ้ำ ไม่หาย
        full = await parallels(sutta_id="sn56.11", limit=100)
        seen: dict[str, list] = {"in_corpus": [], "elsewhere": []}
        offset = 0
        while offset is not None:
            page = await parallels(sutta_id="sn56.11", limit=5, offset=offset)
            for key in seen:
                seen[key] += page[key]
            offset = page["page"]["next_offset"]
        check("paging returns the same rows as one call", all(seen[k] == full[k] for k in seen))
        check(
            "totals match the rows",
            (full["total_in_corpus"], full["total_elsewhere"])
            == (len(full["in_corpus"]), len(full["elsewhere"]))
            and sum(full["elsewhere_by_language"].values()) == full["total_elsewhere"],
        )
        big = await parallels(sutta_id="pli-tv-bu-pm", limit=5000)
        check("limit is capped", len(big["in_corpus"]) <= 100 < big["total_in_corpus"])

        none = await parallels(sutta_id="thag1.1")
        check("no listed parallels is a message, not an error", "message" in none and "error" not in none, none)
        for bad in ("mn9999", "x' OR 1=1", ""):
            got = await parallels(sutta_id=bad)
            check(f"unknown id {bad!r} is an error", "error" in got, got)

    # host จริงมีทั้งที่คุยโปรโตคอลใหม่ (server/discover) และแบบ initialize เดิม
    for mode in ("auto", "legacy"):
        async with Client(url, mode=mode) as client:
            print(f"\nskills, protocol {client.session.protocol_version}")

            async def request(method: str, **params: Any) -> dict[str, Any]:
                result = await client.session.send_request(
                    Request(method=method, params=AnyParams(**params)), AnyResult
                )
                return result.model_dump(by_alias=True, exclude_none=True)

            # ช่อง extensions ไม่มีในสเปก 2025-11-25 และ SDK ตัดทิ้งให้ ฝั่งเก่าจึงเห็น
            # skill เป็น resource ธรรมดา แต่เมธอด skills/* ยังตอบ
            if mode == "auto":
                caps = client.session.server_capabilities
                check("skills extension is declared", EXTENSION_ID in (caps.extensions or {}), caps)
            listing = await request("skills/list")
            skills = {s["uri"]: s for s in listing["skills"]}
            check("skills/list has the research skill", SKILL in skills, list(skills))
            resources = {str(r.uri): r for r in await client.list_resources()}
            for uri, skill in skills.items():
                listed = [f["uri"] for f in skill["resources"]]
                check(f"{uri} lists itself", uri in listed and len(set(listed)) == len(listed))
                root = uri.removesuffix("SKILL.md")
                served = {u for u in resources if u.startswith(root)}
                check(f"{uri} lists every file served", served == set(listed), served ^ set(listed))
                check(f"{uri} path ends in its name", root.rstrip("/").rsplit("/", 1)[-1] == skill["frontmatter"]["name"])
                for f in skill["resources"]:
                    raw = (await client.read_resource(f["uri"]))[0].text.encode()
                    check(
                        f"{f['uri']} matches its digest and size",
                        f["digest"] == "sha256:" + hashlib.sha256(raw).hexdigest()
                        and f["size"] == len(raw),
                    )
                    if f["uri"] == uri:
                        front = yaml.safe_load(raw.decode().split("---\n")[1])
                        check(f"{uri} frontmatter is verbatim", front == skill["frontmatter"])
                one = await request("skills/get", uri=uri)
                check(f"skills/get {uri} equals its listing", one["skill"] == skill)
            try:
                await request("skills/get", uri="skill://nope/SKILL.md")
                check("skills/get on an unknown uri fails", False, "no error")
            except MCPError as e:
                check("skills/get on an unknown uri is -32602", e.error.code == -32602, e.error)

            # skill ต้องพูดถึง tool ที่มีจริง (ชื่อผิด = โมเดลเรียกแล้ว error)
            text = (await client.read_resource(SKILL))[0].text
            check("the skill mentions get_parallels", "`get_parallels`" in text)

    print(f"\n{'❌ ' + str(failures) + ' failed' if failures else '✅ all passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(os.environ.get("MCP_URL", DEFAULT_URL))))
