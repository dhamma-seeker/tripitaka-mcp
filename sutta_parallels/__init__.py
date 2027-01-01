"""คู่เทียบของพระสูตร จากข้อมูล parallels ของ SuttaCentral.

ข้อมูลอยู่ใน data.json.gz ข้างไฟล์นี้ ไม่ได้อยู่ในฐานข้อมูล จึงใช้ได้ทั้ง Postgres
กับ SQLite โดยไม่ต้องสร้าง dump ใหม่ (สร้างด้วย scripts/build_parallels.py).

ความหมายตามต้นทาง:
- `parallels` รายการที่ไม่มี `~` เป็นคู่เทียบเต็มของกันและกัน ส่วนที่มี `~` คล้าย
  กับรายการที่ไม่มี `~` ทิศเดียว ต้นทางไม่อนุมานทิศกลับ เราก็ไม่อนุมาน
- `mentions` / `retells` รายการแรกคือตัวที่ถูกอ้างหรือถูกเล่าซ้ำ ที่เหลือคือผู้อ้าง
- `#` ต่อท้าย id แปลว่าเฉพาะข้อความช่วงนั้น ไม่ใช่ทั้งสูตร
"""

from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).resolve().parent / "data.json.gz"

# เรียงตามความใกล้ — ใช้ทั้งจัดลำดับผลและเลือกเมื่อคู่เดียวกันมีหลายความสัมพันธ์
RELATIONS = ("full", "resembling", "quoted_in", "quotes", "retold_in", "retells")


class _Index:
    def __init__(self) -> None:
        data = json.loads(gzip.decompress(_DATA.read_bytes()))
        self.source: dict[str, dict[str, str]] = data["source"]
        self.groups: list[tuple[int, list[str]]] = data["groups"]
        self.resolved: dict[str, list] = data["resolved"]
        self.collections: dict[str, list] = data["collections"]
        self.external: dict[str, str] = data["external"]
        # sutta_id หรือ id ของ SuttaCentral → ตำแหน่ง (กลุ่ม, ลำดับในกลุ่ม)
        self.places: dict[str, list[tuple[int, int]]] = {}
        for g, (_, refs) in enumerate(self.groups):
            for i, raw in enumerate(refs):
                ref = raw.removeprefix("~")
                hit = self.resolved.get(ref)
                for key in {ref.partition("#")[0], *(hit[0] if hit else ())}:
                    self.places.setdefault(key, []).append((g, i))


@lru_cache(maxsize=1)
def _index() -> _Index:
    return _Index()


def source() -> dict[str, dict[str, str]]:
    return _index().source


def known(uid: str) -> bool:
    return uid in _index().places


def _relations(kind: int, refs: list[str], i: int) -> list[tuple[str, str]]:
    """(ความสัมพันธ์, id อีกฝั่ง) เมื่อมองจากรายการที่ i."""
    if kind == 0:
        if refs[i].startswith("~"):
            return []
        return [
            ("resembling" if r.startswith("~") else "full", r.removeprefix("~"))
            for j, r in enumerate(refs)
            if j != i
        ]
    forward, back = (("quoted_in", "quotes"), ("retold_in", "retells"))[kind - 1]
    bare = [r.removeprefix("~") for r in refs]
    return [(forward, r) for r in bare[1:]] if i == 0 else [(back, bare[0])]


def _place(prefix: str, ref: str, hit: list | None) -> dict[str, Any]:
    """segment ที่อ้างถึง ใส่เฉพาะเมื่อชี้ได้แน่ชัด."""
    if not hit or not hit[1]:
        return {}
    place = {f"{prefix}segment_id": hit[1]}
    if hit[2] != hit[1]:
        place[f"{prefix}last_segment_id"] = hit[2]
    return place


def find(uid: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(คู่เทียบในคลัง, คู่เทียบนอกคลัง) ของ sutta_id หรือ id ของ SuttaCentral."""
    idx = _index()
    found: dict[tuple, tuple[str, str, str]] = {}
    for g, i in idx.places.get(uid, ()):
        kind, refs = idx.groups[g]
        mine = refs[i].removeprefix("~")
        for relation, other in _relations(kind, refs, i):
            if other.partition("#")[0] == mine.partition("#")[0]:
                continue  # สองช่วงของสูตรเดียวกัน
            # full กับ resembling ซ้ำคู่กันได้ เก็บอันที่ใกล้กว่า ส่วนการอ้างเป็นคนละเรื่อง
            family = "parallel" if relation in RELATIONS[:2] else relation
            key = (mine, other, family)
            if key not in found or RELATIONS.index(relation) < RELATIONS.index(found[key][0]):
                found[key] = (relation, mine, other)

    inside, outside = [], []
    for relation, mine, other in found.values():
        whole = "#" not in mine and "#" not in other
        row: dict[str, Any] = {"id": other, "relation": relation, "whole_text": whole}
        if mine != uid:
            row["this_id"] = mine
            row |= _place("this_", mine, idx.resolved.get(mine))
        hit = idx.resolved.get(other)
        if hit:
            row["sutta_id"] = hit[0][0]
            if len(hit[0]) > 1:
                row["sutta_ids"] = hit[0]
            row |= _place("", other, hit)
            inside.append(row)
        else:
            key = idx.external.get(other.partition("#")[0])
            name, language = idx.collections[key] if key else (None, None)
            outside.append({**row, "collection": name, "language": language})

    def rank(row: dict[str, Any]) -> tuple:
        return (RELATIONS.index(row["relation"]), not row["whole_text"])

    # sort คงลำดับเดิมของต้นทางไว้ภายในอันดับเดียวกัน
    return sorted(inside, key=rank), sorted(outside, key=rank)
