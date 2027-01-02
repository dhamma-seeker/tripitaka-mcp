"""เทียบงานเดียวกันแบบเรียก tool ตรง ๆ กับแบบ Code Mode.

นับตัวอักษรที่โมเดลต้องอ่านและเขียน: รายการ tool, คำสั่งที่ส่ง, ผลที่ได้กลับ
ไม่ได้ให้โมเดลจริงทำงาน สคริปต์เขียนไว้ให้ถูกตั้งแต่ครั้งแรก ตัวเลขฝั่ง Code Mode
จึงเป็นกรณีที่ดีที่สุด.  ใช้: python compare.py <url ปกติ> <url code mode>
"""

import asyncio
import json
import sys
import time

from fastmcp import Client

TERMS = ["mettā", "karuṇā", "muditā", "upekkhā", "dukkha", "anicca", "anattā", "nibbāna"]
S = "survey_corpus"
# งาน: (tool ที่ต้องดู schema, คำสั่งแบบปกติ, สคริปต์ Code Mode)
TASKS = {
    "look up one word": (
        ["get_word_definition"],
        [("get_word_definition", {"word": "sati"})],
        'return await call_tool("get_word_definition", {"word": "sati"})',
    ),
    "count 8 terms": (
        [S],
        [(S, {"keyword": t, "counts_only": True}) for t in TERMS],
        f"out = {{}}\nfor t in {json.dumps(TERMS, ensure_ascii=False)}:\n"
        f'    r = await call_tool("{S}", {{"keyword": t, "counts_only": True}})\n'
        '    x = r["lexical"]\n'
        '    out[t] = [x["total_segments"], x["total_suttas"], x["by_pitaka"], x["matched_forms"]]\n'
        "return out",
    ),
    "suttas with both of two terms": (
        [S],
        "intersect",
        "async def suttas(k):\n    ids, cur = set(), None\n    while True:\n"
        f'        r = await call_tool("{S}", {{"keyword": k, "page_size": 200, **({{"cursor": cur}} if cur else {{}})}})\n'
        '        x = r["lexical"]\n        ids |= {i["sutta_id"] for i in x["results"]}\n'
        '        cur = x.get("next_cursor")\n        if not cur:\n            return ids\n'
        'return sorted(await suttas("karuṇā") & await suttas("muditā"))',
    ),
    "one word inside a long sutta": (
        ["get_sutta"],
        [("get_sutta", {"sutta_id": "dn16"})],
        'r = await call_tool("get_sutta", {"sutta_id": "dn16"})\n'
        'return [[s["segment_id"], s["text_pali"], s.get("text_english")] for s in r["segments"] '
        'if "appamād" in (s["text_pali"] or "")]',
    ),
    "read a whole sutta": (
        ["get_sutta"],
        [("get_sutta", {"sutta_id": "sn45.8"})],
        'return await call_tool("get_sutta", {"sutta_id": "sn45.8"})',
    ),
}


def size(x) -> int:
    return len(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))


async def call(client: Client, name: str, args: dict) -> tuple[str, int]:
    r = await client.call_tool(name, args, raise_on_error=False)
    text = "".join(c.text for c in r.content if getattr(c, "text", None))
    if r.is_error:
        raise RuntimeError(f"{name}: {text[:300]}")
    return text, size(args) + size(text)


async def catalog(client: Client) -> int:
    return sum(size(t.name) + size(t.description or "") + size(t.input_schema) for t in await client.list_tools())


async def plain(client: Client, steps) -> tuple[int, int]:
    if steps != "intersect":
        return len(steps), sum([(await call(client, n, a))[1] for n, a in steps])
    calls = chars = 0
    for k in ("karuṇā", "muditā"):
        cur = None
        while True:
            text, n = await call(client, S, {"keyword": k, "page_size": 200, **({"cursor": cur} if cur else {})})
            calls, chars, cur = calls + 1, chars + n, json.loads(text)["lexical"].get("next_cursor")
            if not cur:
                break
    return calls, chars


async def main() -> None:
    async with Client(sys.argv[1]) as a, Client(sys.argv[2]) as b:
        print(f"tool list: plain {await catalog(a):,} chars, code mode {await catalog(b):,} chars")
        print(f"{'task':32}{'plain':>22}{'code mode':>22}  (requests / characters / seconds)")
        for name, (tools, steps, code) in TASKS.items():
            t = time.perf_counter()
            n, chars = await plain(a, steps)
            ta = time.perf_counter() - t
            t = time.perf_counter()
            schema = (await call(b, "get_schema", {"tools": tools}))[1]
            out, used = await call(b, "execute", {"code": code})
            tb = time.perf_counter() - t
            print(f"{name:32}{f'{n} / {chars:,} / {ta:.2f}':>22}{f'2 / {schema + used:,} / {tb:.2f}':>22}  {out[:90]}")


asyncio.run(main())
