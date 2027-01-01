"""Output schemas ของ MCP tools — บอกชื่อฟิลด์ให้ client และโค้ดที่เรียก tool ต่อกัน.

เดิม schema ที่ FastMCP สร้างจาก `dict[str, Any]` เป็นแค่ `{"type": "object"}` client
จึงรู้ชื่อฟิลด์ได้ทางเดียวคืออ่าน docstring หรือลองเรียกดู.

กติกาของไฟล์นี้:
- ห้ามใส่ `required` และห้ามปิด `additionalProperties`. tool ทุกตัวคืน
  `{"error": ...}` หรือ `{"message": ...}` ได้ และ MCP client หลายตัว validate
  structuredContent กับ schema ก่อนส่งให้โมเดล ถ้าเข้มเกินจริง ผลลัพธ์ทั้งก้อนหาย
- ฟิลด์ที่เป็น null ได้ต้องประกาศ null (คำแปลไม่มีในอภิธรรม, ภาษาที่ปิดอยู่)
- ไม่ใส่ description: ความหมายอยู่ใน docstring แล้ว และ schema ถูกส่งไปกับ
  tools/list ทุกครั้ง
- เพิ่มฟิลด์ใน tool แล้วต้องเพิ่มที่นี่ — scripts/test_output_schemas.py จับให้
"""

from __future__ import annotations

from typing import Any

Schema = dict[str, Any]

STR: Schema = {"type": "string"}
INT: Schema = {"type": "integer"}
NUM: Schema = {"type": "number"}
BOOL: Schema = {"type": "boolean"}
STR_N: Schema = {"type": ["string", "null"]}
INT_N: Schema = {"type": ["integer", "null"]}


def _obj(**props: Schema) -> Schema:
    return {"type": "object", "properties": props}


def _arr(items: Schema) -> Schema:
    return {"type": "array", "items": items}


def _map(values: Schema) -> Schema:
    """object ที่ key เป็นข้อมูล (เช่น รหัสปิฎก) ไม่ใช่ชื่อฟิลด์คงที่."""
    return {"type": "object", "additionalProperties": values}


def _tool(**props: Schema) -> Schema:
    """ผลลัพธ์ระดับบนสุดของ tool ที่คืน dict — error มาแทนที่ฟิลด์อื่นได้เสมอ."""
    return _obj(**props, error=STR)


def _list_tool(**props: Schema) -> Schema:
    """tool ที่คืน list — FastMCP ห่อเป็น {"result": [...]} ตามธงนี้.

    ธง `x-fastmcp-wrap-result` ต้องอยู่ ไม่งั้น structuredContent จะเป็น array เปล่า
    ซึ่งผิดจากที่ client เดิมเคยได้.
    """
    return {
        **_obj(result=_arr(_obj(**props, message=STR, error=STR))),
        "x-fastmcp-wrap-result": True,
    }


_NAMES = _obj(pali=STR_N, thai=STR_N, english=STR_N)

_XREF = _obj(
    tripitaka_mcp_reader=_obj(
        url=STR, segment_url=STR, is_primary=BOOL, shows=STR, open_in_chat=STR
    )
)

# แถวผลค้นหา: ภาษาที่ปิดอยู่ถูกตัด key ทิ้ง ไม่ได้คืนเป็น null
_HIT: dict[str, Schema] = {
    "segment_id": STR,
    "sutta_id": STR,
    "text_pali": STR_N,
    "text_english": STR_N,
    "text_thai": STR_N,
    "cross_reference": _XREF,
}
_SURVEY_HIT = {k: v for k, v in _HIT.items() if k != "text_thai"}

_TITLE_N: Schema = {
    "type": ["object", "null"],
    "properties": {"pali": STR_N, "english": STR_N},
}
_PARALLEL: dict[str, Schema] = {
    "id": STR,
    "relation": STR,
    "whole_text": BOOL,
    "this_id": STR,
    "this_segment_id": STR,
    "this_last_segment_id": STR,
}

OUTPUT_SCHEMAS: dict[str, Schema] = {
    "search_by_keyword": _list_tool(
        **_HIT, edition=STR_N, similarity=NUM, word_similarity=NUM
    ),
    "search_semantic": _list_tool(**_HIT, distance=NUM),
    "search_hybrid": _list_tool(**_HIT, rrf_score=NUM),
    "survey_corpus": _tool(
        query=STR,
        language=STR,
        match_scope=STR,
        mode=STR,
        counts_only=BOOL,
        lexical=_obj(
            complete=BOOL,
            total_segments=INT,
            total_suttas=INT,
            by_pitaka=_map(INT),
            matched_forms=_arr(STR),
            forms_truncated=BOOL,
            page=_obj(cursor=INT, page_size=INT, returned=INT, next_cursor=INT_N),
            results=_arr(_obj(**_SURVEY_HIT)),
            message=STR,
        ),
        semantic=_obj(
            available=BOOL,
            exhaustive=BOOL,
            note=STR,
            threshold=NUM,
            returned=INT,
            new_concept_finds=INT,
            capped=BOOL,
            results=_arr(_obj(**_SURVEY_HIT, distance=NUM, in_lexical=BOOL)),
        ),
    ),
    "get_sutta": _tool(
        sutta_id=STR,
        title=_NAMES,
        nikaya=_NAMES,
        pitaka=_NAMES,
        edition=STR_N,
        total_segments=INT,
        segment_count=INT,
        segments=_arr(
            _obj(segment_id=STR, text_pali=STR_N, text_english=STR_N, text_thai=STR_N)
        ),
        page=_obj(offset=INT, returned=INT, has_more=BOOL, next_offset=INT_N),
        mode=STR,
        section_count=INT,
        sections=_arr(
            _obj(
                key=STR,
                group=STR,
                title=_NAMES,
                header_segment_id=STR,
                first_segment_id=STR,
                last_segment_id=STR,
                offset=INT,
                segment_count=INT,
            )
        ),
        cross_reference=_XREF,
    ),
    "list_structure": _tool(
        pitakas=_map(
            _obj(
                name_pali=STR_N,
                name_thai=STR_N,
                name_english=STR_N,
                nikayas=_arr(
                    _obj(
                        code=STR,
                        name_pali=STR_N,
                        name_thai=STR_N,
                        name_english=STR_N,
                        sutta_count=INT,
                        segment_count=INT,
                        active=BOOL,
                    )
                ),
            )
        )
    ),
    "get_reference": _tool(
        sutta_id=STR,
        title=_NAMES,
        location=_obj(
            nikaya=_obj(code=STR, pali=STR_N, thai=STR_N, english=STR_N),
            pitaka=_NAMES,
        ),
        segment_count=INT,
        citation_format=STR,
        cross_reference=_XREF,
    ),
    "get_parallels": _tool(
        sutta_id=STR,
        title=_TITLE_N,
        total_in_corpus=INT,
        total_elsewhere=INT,
        elsewhere_by_language=_map(INT),
        in_corpus=_arr(
            _obj(
                **_PARALLEL,
                sutta_id=STR,
                sutta_ids=_arr(STR),
                segment_id=STR,
                last_segment_id=STR,
                title=_TITLE_N,
                cross_reference=_XREF,
            )
        ),
        elsewhere=_arr(_obj(**_PARALLEL, collection=STR_N, language=STR_N)),
        page=_obj(offset=INT, limit=INT, next_offset=INT_N),
        source=STR,
        message=STR,
        cross_reference=_XREF,
    ),
    "list_editions": _list_tool(
        edition=STR_N,
        translator=STR_N,
        language=STR,
        segment_count=INT,
        sutta_count=INT,
    ),
    "compare_translations": _tool(
        segment_id=STR,
        sutta_id=STR,
        text_pali=STR_N,
        text_english=STR_N,
        text_thai_default=STR_N,
        translations=_arr(
            _obj(edition=STR_N, translator=STR_N, language=STR, text=STR_N)
        ),
        total_editions=INT,
        cross_reference=_XREF,
    ),
    "get_word_definition": _tool(
        word=STR,
        definitions=_arr(
            _obj(
                source=STR_N,
                text=STR_N,
                attribution=_obj(
                    title=STR, author=STR, license=STR, source_url=STR, note=STR
                ),
            )
        ),
        related_words=_arr(STR),
        appears_in_context=_arr(
            _obj(
                sutta_id=STR,
                segment_id=STR,
                pali=STR_N,
                english=STR_N,
                thai=STR_N,
                cross_reference=_XREF,
            )
        ),
        notice=STR,
        note=STR,
        suggestions=_arr(_obj(word=STR, source=STR_N, text=STR_N)),
    ),
    "verify_quote": _tool(
        verdict=STR,
        matches=_arr(
            _obj(
                sutta_id=STR,
                segment_id=STR,
                source_layer=STR_N,
                field=STR,
                text=STR_N,
                similarity=NUM,
                coverage=NUM,
                contained=BOOL,
                spans=INT,
                cross_reference=_XREF,
            )
        ),
        searched_tokens=_arr(STR),
        quote=STR,
        note=STR,
        notice=STR,
    ),
    "define_from_suttas": _tool(
        term=STR,
        definitions=_arr(
            _obj(
                sutta_id=STR,
                segment_id=STR,
                pali=STR_N,
                english=STR_N,
                kind=STR,
                detail=STR_N,
                markers=_arr(STR),
                source_layer=STR_N,
                block=_arr(_obj(segment_id=STR, pali=STR_N, english=STR_N)),
                also_appears_elsewhere=INT,
                context=BOOL,
                cross_reference=_XREF,
            )
        ),
        answer_type=STR,
        answer_type_guidance=STR,
        member_of=STR,
        note=STR,
        notice=STR,
    ),
    "parse_pali_word": _tool(
        original_word=STR,
        matched_suffixes_removed=_arr(STR),
        possible_stems=_arr(STR),
        guidance=STR,
    ),
    "open_sutta_viewer": _tool(
        ref=STR,
        title=STR,
        target_segment_id=STR_N,
        segments=_arr(_obj(id=STR, pali=STR, en=STR, tr=STR)),
        total=INT,
        truncated=BOOL,
        offset=INT,
        next_offset=INT_N,
        reader_url=STR,
        translation_language=STR,
        translation_disclaimer=STR,
        translations_dropped=_arr(STR),
        translation_hint=STR,
    ),
}
