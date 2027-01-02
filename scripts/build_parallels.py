"""สร้าง sutta_parallels/data.json.gz จากข้อมูล parallels ของ SuttaCentral.

ใช้ (ต้องมีฐาน SQLite ที่ `tripitaka-mcp init` โหลดมา):
    git clone --filter=blob:none --sparse https://github.com/suttacentral/sc-data.git /tmp/sc-data
    git -C /tmp/sc-data sparse-checkout set relationship misc
    git clone --depth 1 --filter=blob:none --sparse -b published https://github.com/suttacentral/bilara-data.git /tmp/bilara
    git -C /tmp/bilara sparse-checkout set reference/pli/ms/sutta/kn/{snp,thag,thig}
    .venv/bin/python scripts/build_parallels.py /tmp/sc-data /tmp/bilara

sc-data ต้องมีประวัติ commit ย้อนไปถึงครั้งที่ parallels.json แก้ล่าสุด (ห้าม --depth 1)
เพราะ get_parallels แสดงวันนั้นเป็นวันที่ของข้อมูล.

จับคู่ id ของ SuttaCentral กับ sutta_id/segment_id ในคลังของเราไว้ตั้งแต่ตอน build
runtime จึงไม่ต้องเดา และไฟล์ที่ได้ใช้ร่วมกันทั้ง Postgres กับ SQLite.

รูปแบบข้อมูลต้นทาง: https://github.com/suttacentral/suttacentral/wiki/Parallels-information
"""

from __future__ import annotations

import gzip
import json
import re
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from db.sqlite_connection import resolve_db_path  # noqa: E402

OUT = ROOT / "sutta_parallels" / "data.json.gz"
KINDS = ("parallels", "mentions", "retells")

# ภาษาต้นฉบับของชุดที่รหัสไม่ได้ขึ้นต้นด้วยรหัสภาษา ชุดที่ไม่แน่ใจปล่อยว่าง
LANGUAGE = {
    "lzh": "da ma sa sa-2 sa-3 ea ea-2 t t1670b kag",
    "san": "arv avs cps divy lal mbh mkv sag sbh sf sht uv uvs",
    "xct": "d q kg up uv-kg",
    "pgd": "gdhp g2dhp g3dhp gf",
    "pra": "pdhp pf isi suy utt",
    "uig": "uf",
    "kho": "kf",
    "pli": "an bv cnd cp dhp dn ds dt iti ja kp kv mil mn mnd ne patthana pe pp ps pv "
    "sn snp tha-ap thag thi-ap thig ud vb vv ya",
}
LANGUAGE_OF = {uid: lang for lang, uids in LANGUAGE.items() for uid in uids.split()}
# ไม่มีใน uid_expansion.json ของ SuttaCentral
EXTRA_NAMES = {"uv-kg": "Udānavarga (Kangyur)"}

_RANGE = re.compile(r"^(.*?)(\d+)(?:-(\d+))?$")
_RULE_IN_PM = re.compile(r"^(pli-tv-b[ui]-pm)-[a-z]+\d")


PARALLELS = "relationship/parallels.json"


def last_commit(repo: Path, path: str = ".") -> dict[str, str]:
    """commit ล่าสุดที่แก้ path (ค่าเริ่มต้นคือทั้ง repo)."""

    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    commit, date = git("log", "-1", "--format=%H %cs", "--", path).split()
    if path != ".":
        # ใน shallow clone commit แรกสุดดูเหมือนแก้ทุกไฟล์ วันที่ที่ได้จะผิด
        shallow = repo / git("rev-parse", "--git-path", "shallow")
        if shallow.exists() and commit in shallow.read_text().split():
            raise SystemExit(f"{repo} is too shallow to date {path}: fetch more history")
    return {"commit": commit, "date": date}


def parse_range(uid: str) -> tuple[str, int, int] | None:
    m = _RANGE.match(uid)
    return (m[1], int(m[2]), int(m[3] or m[2])) if m else None


class Corpus:
    def __init__(self, db_path: str, reference_dir: Path) -> None:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        self.segments: dict[str, list[str]] = defaultdict(list)  # prefix → segment ids
        self.sutta_of: dict[str, str] = {}  # prefix → sutta_id
        for sutta_id, seg in con.execute(
            "SELECT s.sutta_id, g.segment_id FROM segment g "
            "JOIN section s ON s.id = g.section_id ORDER BY g.id"
        ):
            prefix = seg.split(":")[0]
            self.segments[prefix].append(seg)
            self.sutta_of.setdefault(prefix, sutta_id)
        self.suttas = set(self.sutta_of.values())
        self.segment_set = {s for segs in self.segments.values() for s in segs}
        con.close()

        self.by_stem: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
        for prefix, sutta_id in self.sutta_of.items():
            if r := parse_range(prefix):
                self.by_stem[r[0]].append((r[1], r[2], sutta_id))

        # เลขคาถา vns → (segment แรก, segment สุดท้าย)
        self.verses: dict[tuple[str, str], tuple[str, str]] = {}
        for path in reference_dir.rglob("*_reference.json"):
            current: tuple[str, str] | None = None
            for seg, refs in json.loads(path.read_text()).items():
                if seg not in self.segment_set:
                    continue
                verse = re.search(r"\bvns\d+[a-z]?\b", refs)
                if verse:
                    current = (seg.split(":")[0], verse[0])
                if current:
                    first = self.verses.get(current, (seg, seg))[0]
                    self.verses[current] = (first, seg)

    def suttas_for(self, uid: str) -> list[str]:
        if uid in self.suttas:
            return [uid]
        if uid in self.sutta_of:
            return [self.sutta_of[uid]]
        if m := _RULE_IN_PM.match(uid):
            return [m[1]] if m[1] in self.suttas else []
        # `mil3.5.3-mil3.5.4` → `mil3.5.3-4`
        uid = re.sub(r"^((?:.*\.)?)(\d+)-\1(\d+)$", r"\1\2-\3", uid)
        r = parse_range(uid)
        if not r:
            return []
        hits = sorted(h for h in self.by_stem[r[0]] if h[0] <= r[2] and h[1] >= r[1])
        return list(dict.fromkeys(h[2] for h in hits))

    def span(self, uid: str, fragment: str) -> tuple[str, str] | None:
        """ช่วง segment ของส่วนที่อ้างถึง หรือ None ถ้าชี้ไม่ได้แน่ชัด."""
        ends = []
        for part in fragment.split("-#"):
            seg = f"{uid}:{part}"
            if seg in self.segment_set:
                ends.append((seg, seg))
            elif (uid, part) in self.verses:
                ends.append(self.verses[uid, part])
            else:
                return None
        return ends[0][0], ends[-1][1]

    def resolve(self, ref: str) -> list | None:
        """[sutta_ids, segment แรก, segment สุดท้าย] หรือ None ถ้าไม่อยู่ในคลัง."""
        uid, _, fragment = ref.partition("#")
        suttas = self.suttas_for(uid)
        if not suttas:
            return None
        span = None
        if fragment:
            span = self.span(uid, fragment)
        elif uid not in self.suttas and uid in self.segments:
            # เช่น dhp1 ซึ่งอยู่ในสูตร dhp1-20
            # ข้ามหัวเรื่อง (`:0.1` หรือ `:0`)
            body = [s for s in self.segments[uid] if not re.search(r":0(\.|$)", s)]
            body = body or self.segments[uid]
            span = body[0], body[-1]
        return [suttas, *(span or (None, None))]


class Collections:
    """ชื่อชุดคัมภีร์กับภาษาต้นฉบับของข้อความที่ไม่อยู่ในคลัง."""

    def __init__(self, expansions: list[dict[str, str]]) -> None:
        self.names = {e["uid"]: e["name"].strip() for e in expansions} | EXTRA_NAMES
        # ยาวก่อน: `sa-2` ต้องมาก่อน `sa`
        self.uids = sorted(LANGUAGE_OF, key=len, reverse=True)
        self.languages = {"lzh", "san", "xct", "pgd", "pra", "pli", "uig", "kho"}

    def of(self, uid: str) -> tuple[str, str | None, str | None] | None:
        """(รหัสชุด, ชื่อ, ภาษา) — None สำหรับรายการที่เป็นชื่อเขียนเต็มอยู่แล้ว."""
        if " " in uid:
            return None
        # วินัย: lzh-dg-bi-pm-pc12 → Dharmaguptaka Bhikkhunī Pātimokkha Pācittiya
        head, _, rest = uid.partition("-")
        if head in self.languages and rest:
            tokens = re.match(r"[a-z]+(?:-[a-z]+)*", rest)
            if tokens:
                words = [self.names.get(t, t) for t in tokens[0].split("-")]
                return f"{head}-{tokens[0]}", " ".join(words), self.names[head]
        for known in self.uids:
            if re.match(re.escape(known) + r"(?![a-z])", uid):
                return known, self.names[known], self.names[LANGUAGE_OF[known]]
        m = re.match(r"[a-z]+", uid)
        key = m[0] if m else uid
        return key, self.names.get(key), None


def main(sc_data: Path, bilara: Path) -> None:
    corpus = Corpus(resolve_db_path(), bilara / "reference")
    collections = Collections(
        json.loads((sc_data / "misc" / "uid_expansion.json").read_text())
    )
    groups, resolved, external = [], {}, {}
    unlocated = Counter()
    for entry in json.loads((sc_data / PARALLELS).read_text()):
        for kind, refs in entry.items():
            if kind not in KINDS:
                raise SystemExit(f"unknown relationship kind {kind!r}: format changed")
            bare = [r.removeprefix("~") for r in refs]
            hits = {r: corpus.resolve(r) for r in bare}
            if not any(hits.values()):
                continue  # ไม่เกี่ยวกับคลังของเราเลย
            groups.append([KINDS.index(kind), refs])
            for ref, hit in hits.items():
                uid, _, fragment = ref.partition("#")
                if hit:
                    resolved[ref] = hit
                    if fragment and not hit[1]:
                        unlocated[uid] += 1
                else:
                    external[uid] = collections.of(uid)

    names = {c[0]: [c[1], c[2]] for c in external.values() if c}
    data = {
        "source": {
            "sc-data": last_commit(sc_data, PARALLELS),
            "bilara-data": last_commit(bilara),
        },
        "groups": groups,
        "resolved": resolved,
        "collections": dict(sorted(names.items())),
        "external": {u: c[0] for u, c in sorted(external.items()) if c},
    }
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    OUT.write_bytes(gzip.compress(raw, 9, mtime=0))  # mtime คงที่ = build ซ้ำได้ไฟล์เดิม

    linked = {s for hit in resolved.values() for s in hit[0]}
    print(f"groups {len(groups)} · ids in corpus {len(resolved)} · outside {len(external)}")
    print(f"suttas with an entry: {len(linked)} of {len(corpus.suttas)}")
    print(f"passages we could not place on a segment: {sum(unlocated.values())} {dict(unlocated.most_common(12))}")
    print(f"collections without a name: {[k for k, v in names.items() if not v[0]]}")
    print(f"collections without a language: {[k for k, v in names.items() if not v[1]]}")
    pali_out = sorted(u for u, c in external.items() if c and names[c[0]][1] == "Pāli")
    print(f"Pāli ids not in corpus: {len(pali_out)} {pali_out[:8]}")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
