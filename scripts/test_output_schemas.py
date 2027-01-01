"""Contract test — ผลลัพธ์จริงของทุก tool ต้องตรงกับ output schema ที่ประกาศไว้.

schema อยู่ใน output_schemas.py แยกจากโค้ดที่สร้างผลลัพธ์ จึงเคลื่อนออกจากกันได้
โดยไม่มีอะไรเตือน และเคลื่อนได้สองทาง:

1. ชนิดข้อมูลผิด → client ที่ validate จะทิ้งผลลัพธ์ทั้งก้อน (ผู้ใช้เห็น error)
2. ฟิลด์จริงไม่อยู่ใน schema → ไม่มีอะไรพัง แต่โค้ดที่เรียก tool ไม่รู้ว่ามีฟิลด์นั้น

เทสนี้ตรวจทั้งสองทาง รวมกรณี error/ไม่พบ และตรวจว่า `counts_only` ให้ตัวเลข
เดียวกับการเรียกปกติโดยไม่แนบข้อความ `define_from_suttas` ส่งธง `context` และ
พจนานุกรมทุกฉบับมีข้อมูลจริง (ตารางว่างตอบ "not found" ซึ่งผ่าน schema).

ใช้ (รันกับทั้งสอง backend):
    MCP_URL=http://127.0.0.1:8765/mcp .venv/bin/python scripts/test_output_schemas.py

tool ที่ server ไม่ได้ลงทะเบียน (semantic/hybrid ใน local mode, viewer เมื่อปิด flag)
จะขึ้น SKIP ไม่นับเป็น fail. Exit code 0 ถ้าผ่านหมด, 1 ถ้ามี fail
"""

import asyncio
import json
import os
import sys

import jsonschema
from fastmcp import Client

DEFAULT_URL = "https://mcp.tripitaka-mcp.com/mcp"

CASES: list[tuple[str, dict]] = [
    ("search_by_keyword", {"keyword": "ānāpānassati", "limit": 3}),
    ("search_by_keyword", {"keyword": "zxqwvbqq"}),
    ("search_semantic", {"query": "mindfulness of breathing", "limit": 3}),
    ("search_hybrid", {"query": "mindfulness of breathing", "limit": 3}),
    ("survey_corpus", {"keyword": "kusinārā"}),
    ("survey_corpus", {"keyword": "kusinārā", "counts_only": True}),
    ("survey_corpus", {"keyword": "ānāpānassati", "mode": "thorough", "sem_limit": 5}),
    ("survey_corpus", {"keyword": "zxqwvbqq"}),
    ("survey_corpus", {"keyword": " "}),
    ("get_sutta", {"sutta_id": "mn118", "language": "all", "limit": 5}),
    ("get_sutta", {"sutta_id": "ds1.1", "language": "all", "limit": 5}),
    ("get_sutta", {"sutta_id": "dn16", "mode": "outline"}),
    ("get_sutta", {"sutta_id": "mn1", "mode": "outline"}),
    ("get_sutta", {"sutta_id": "mn9999"}),
    ("list_structure", {}),
    ("get_reference", {"sutta_id": "mn118"}),
    ("get_reference", {"sutta_id": "mn9999"}),
    ("get_parallels", {"sutta_id": "mn10"}),
    ("get_parallels", {"sutta_id": "dhp1-20", "limit": 100}),
    ("get_parallels", {"sutta_id": "sn54.13"}),
    ("get_parallels", {"sutta_id": "ma98"}),
    ("get_parallels", {"sutta_id": "thag1.1"}),
    ("get_parallels", {"sutta_id": "mn9999"}),
    ("list_editions", {}),
    ("compare_translations", {"segment_id": "mn118:1.1"}),
    ("compare_translations", {"segment_id": "mn9999:1.1"}),
    ("get_word_definition", {"word": "sati"}),
    ("get_word_definition", {"word": "zxqwvbqq"}),
    ("verify_quote", {"text": "sabbe saṅkhārā aniccā"}),
    ("verify_quote", {"text": "zxqwvbqq zxqwvbqq"}),
    ("define_from_suttas", {"term": "dukkha"}),
    ("define_from_suttas", {"term": "vicāra"}),
    ("define_from_suttas", {"term": "zxqwvbqq"}),
    ("parse_pali_word", {"word": "bhikkhūnaṁ"}),
    ("open_sutta_viewer", {"sutta_id": "mn118"}),
    (
        "open_sutta_viewer",
        {
            "sutta_id": "mn118",
            "around": "mn118:1.1",
            "window": 2,
            "translation_language": "th",
            "translation_disclaimer": "ทดสอบ",
            "translations": [
                {"segment_id": "mn118:1.1", "text": "ทดสอบ"},
                {"segment_id": "mn118:99.99", "text": "หล่น"},
            ],
        },
    ),
]

# (keyword, match_scope, pitaka)
COUNTS = [
    ("kusinārā", "word", None),
    ("ānāpānassati", "stem", None),
    ("sati", "word", "vinaya"),
    ("zxqwvbqq", "word", None),
]
# (word, language, source ที่ต้องเจอ) — คำละฉบับ ให้ครบทุกฉบับที่โหลด
DICTIONARY = [
    ("sati", "all", "pts"),
    ("sāvatthī", "en", "dppn"),
    ("ajjuka", "en", "dhammika"),
    ("สติ", "thai", "payutto"),
    ("สติ", "th", "payutto"),
]
COUNT_FIELDS = ("complete", "total_segments", "total_suttas", "by_pitaka", "matched_forms")


def _field(obj, new: str, old: str):
    """MCP SDK v2 เปลี่ยนชื่อฟิลด์เป็น snake_case — รองรับทั้งสองรุ่น."""
    return getattr(obj, new) if hasattr(obj, new) else getattr(obj, old, None)


def undeclared(schema: dict, value, path: str = "$") -> list[str]:
    """หา key ในผลลัพธ์จริงที่ schema ไม่ได้พูดถึง."""
    if isinstance(value, list):
        items = schema.get("items", {})
        return sorted({m for v in value for m in undeclared(items, v, path + "[]")})
    if not isinstance(value, dict):
        return []
    props, extra = schema.get("properties", {}), schema.get("additionalProperties")
    missing = []
    for key, val in value.items():
        if key in props:
            missing += undeclared(props[key], val, f"{path}.{key}")
        elif isinstance(extra, dict):
            missing += undeclared(extra, val, f"{path}.*")
        else:
            missing.append(f"{path}.{key}")
    return missing


async def main(url: str) -> int:
    print(f"target: {url}\n")
    failures = 0

    def report(name: str, detail: str | None) -> None:
        nonlocal failures
        failures += detail is not None
        print(f"{'FAIL' if detail else 'PASS'}  {name}{': ' + detail if detail else ''}")

    async with Client(url) as client:
        schemas = {
            t.name: _field(t, "output_schema", "outputSchema")
            for t in await client.list_tools()
        }
        for name in sorted(set(schemas) - {n for n, _ in CASES}):
            report(name, "tool has no case in this test")

        for name, args in CASES:
            label = f"{name} {json.dumps(args, ensure_ascii=False)[:70]}"
            if name not in schemas:
                print(f"SKIP  {label}: not registered on this server")
                continue
            try:
                # อ่านผลดิบ เพื่อให้ schema ที่ผิดขึ้นเป็นรายงานของเรา
                result = await client.call_tool_mcp(name, args)
                payload = _field(result, "structured_content", "structuredContent")
                if payload is None:
                    report(label, f"no structured content: {result.content}"[:300])
                    continue
                jsonschema.validate(payload, schemas[name])
                extra = undeclared(schemas[name], payload)
                report(label, f"undeclared fields: {extra}" if extra else None)
            except jsonschema.ValidationError as e:
                report(label, f"{e.json_path}: {e.message[:200]}")
            except Exception as e:
                report(label, f"call failed: {e}")

        for kw, scope, pitaka in COUNTS:
            args = {"keyword": kw, "match_scope": scope, "pitaka": pitaka}
            label = f"counts_only == full: {kw} [{scope}, {pitaka or 'all'}]"
            try:
                full = (await client.call_tool("survey_corpus", args)).structured_content
                slim = (
                    await client.call_tool("survey_corpus", {**args, "counts_only": True})
                ).structured_content
                diff = [
                    f for f in COUNT_FIELDS if full["lexical"][f] != slim["lexical"][f]
                ]
                if diff:
                    report(label, f"differs in {diff}")
                elif {"results", "page"} & set(slim["lexical"]) or "results" in slim["semantic"]:
                    report(label, "passages were still returned")
                elif slim.get("counts_only") is not True:
                    report(label, "counts_only flag missing")
                else:
                    report(label, None)
            except Exception as e:
                report(label, f"call failed: {e}")

        for word, lang, source in DICTIONARY:
            label = f"dictionary has data: {word} [{lang}] in {source}"
            try:
                got = (
                    await client.call_tool(
                        "get_word_definition", {"word": word, "language": lang}
                    )
                ).structured_content
                sources = [d["source"] for d in got.get("definitions", [])]
                report(
                    label,
                    None if source in sources else f"got {sources or got.get('error')}",
                )
            except Exception as e:
                report(label, f"call failed: {e}")

        # อุปมาฌานไม่เอ่ยคำว่า jhāna — ต้องมีธงบอก ไม่งั้นอ่านเป็นนิยามของศัพท์
        label = "define_from_suttas flags context similes: jhāna"
        try:
            rows = (
                await client.call_tool("define_from_suttas", {"term": "jhāna"})
            ).structured_content["definitions"]
            flagged = [r["segment_id"] for r in rows if r.get("context") is True]
            report(label, None if flagged else "no row carries context: true")
        except Exception as e:
            report(label, f"call failed: {e}")

    print(f"\n{'❌ ' + str(failures) + ' failed' if failures else '✅ all passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(os.environ.get("MCP_URL", DEFAULT_URL))))
