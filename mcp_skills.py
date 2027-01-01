"""Skills over MCP (SEP-2640) — ส่ง skill ของโปรเจกต์ผ่าน MCP โดยไม่ต้องคัดลอกไฟล์.

แต่ละโฟลเดอร์ใน `skills/` ที่มี SKILL.md คือหนึ่ง skill. ไฟล์ทุกไฟล์เป็น resource
ใต้ `skill://<name>/` และ `skills/list` กับ `skills/get` บอก digest กับขนาดของแต่ละไฟล์.

ไม่ใช้ `SkillProvider` ของ FastMCP 4.1 เพราะทำก่อนสเปกนิ่ง: ไม่มี `skills/list` กับ
`skills/get` และเพิ่ม `_manifest` ที่สเปกไม่รู้จักเข้าไปในโฟลเดอร์ skill.

อ่านไฟล์ครั้งเดียวตอนเริ่ม แล้วเสิร์ฟ bytes ชุดเดียวกับที่คำนวณ digest. host ต้องทิ้ง
skill ที่ digest ไม่ตรง ถ้าอ่านใหม่ทุกครั้งแล้วไฟล์เปลี่ยนระหว่างทาง skill จะโหลดไม่ได้.
"""

from __future__ import annotations

import hashlib
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from fastmcp import FastMCP
from fastmcp.resources import BinaryResource, TextResource
from fastmcp.server.extensions import MethodBinding, ServerExtension
from mcp.shared.exceptions import MCPError
from mcp_types import INVALID_PARAMS, PaginatedRequestParams, RequestParams

SKILLS_DIR = Path(__file__).resolve().parent / "skills"
EXTENSION_ID = "io.modelcontextprotocol/skills"

# เนื้อหาเปลี่ยนเฉพาะตอน deploy และเหมือนกันทุกคน
_LIST_CACHE = {"ttlMs": 3_600_000, "cacheScope": "public"}

# ชื่อ skill ตาม agentskills.io: a-z 0-9 และขีดเดี่ยว ไม่ขึ้นต้น/ลงท้ายด้วยขีด
_NAME_RE = re.compile(r"^(?=.{1,64}$)[a-z0-9]+(-[a-z0-9]+)*$")
_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


@dataclass(frozen=True)
class SkillFile:
    uri: str
    path: str
    mime_type: str
    content: bytes

    def entry(self) -> dict[str, Any]:
        return {
            "uri": self.uri,
            "digest": "sha256:" + hashlib.sha256(self.content).hexdigest(),
            "size": len(self.content),
        }


@dataclass(frozen=True)
class Skill:
    frontmatter: dict[str, Any]
    files: tuple[SkillFile, ...]  # SKILL.md มาก่อนเสมอ

    @property
    def uri(self) -> str:
        return self.files[0].uri

    def entry(self) -> dict[str, Any]:
        return {
            "uri": self.uri,
            "frontmatter": self.frontmatter,
            "resources": [f.entry() for f in self.files],
        }


def _mime_type(path: Path) -> str:
    if path.suffix == ".md":  # Windows บางเครื่องไม่รู้จัก .md
        return "text/markdown"
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def _load_skill(folder: Path) -> Skill:
    main = folder / "SKILL.md"
    match = _FRONTMATTER_RE.match(main.read_bytes().decode("utf-8"))
    frontmatter = yaml.safe_load(match[1]) if match else None
    if not isinstance(frontmatter, dict) or not frontmatter.get("description"):
        raise ValueError(f"{main}: needs YAML frontmatter with name and description")
    if frontmatter.get("name") != folder.name or not _NAME_RE.match(folder.name):
        raise ValueError(
            f"{main}: frontmatter name {frontmatter.get('name')!r} must be a valid "
            f"skill name equal to its folder name {folder.name!r}"
        )
    others = sorted(
        p
        for p in folder.rglob("*")
        if p.is_file() and p != main and not p.name.startswith(".")
    )
    return Skill(
        frontmatter=frontmatter,
        files=tuple(
            SkillFile(
                uri=f"skill://{folder.name}/{p.relative_to(folder).as_posix()}",
                path=p.relative_to(folder).as_posix(),
                mime_type=_mime_type(p),
                content=p.read_bytes(),
            )
            for p in (main, *others)
        ),
    )


def load_skills(directory: Path = SKILLS_DIR) -> dict[str, Skill]:
    """{uri ของ SKILL.md: Skill} — ว่างได้ถ้าไม่มีโฟลเดอร์ แต่ skill ที่ผิดรูปให้ล้ม."""
    skills = [_load_skill(p.parent) for p in sorted(directory.glob("*/SKILL.md"))]
    return {s.uri: s for s in skills}


class SkillGetParams(RequestParams):
    uri: str


class SkillsExtension(ServerExtension):
    identifier = EXTENSION_ID

    def __init__(self, skills: dict[str, Skill]) -> None:
        self._entries = {uri: skill.entry() for uri, skill in skills.items()}

    def methods(self) -> tuple[MethodBinding, ...]:
        return (
            MethodBinding("skills/list", PaginatedRequestParams, self._list),
            MethodBinding("skills/get", SkillGetParams, self._get),
        )

    async def _list(self, _ctx: Any, _params: PaginatedRequestParams) -> dict[str, Any]:
        return {
            "resultType": "complete",
            "skills": list(self._entries.values()),
            **_LIST_CACHE,
        }

    async def _get(self, _ctx: Any, params: SkillGetParams) -> dict[str, Any]:
        entry = self._entries.get(params.uri)
        if entry is None:
            raise MCPError(
                code=INVALID_PARAMS, message=f"Not a skill on this server: {params.uri}"
            )
        return {"resultType": "complete", "skill": entry}


def register_skills(mcp: FastMCP, directory: Path = SKILLS_DIR) -> list[str]:
    """ลงทะเบียน resource ของทุกไฟล์และ extension. คืน uri ของ skill ที่ลงทะเบียน."""
    skills = load_skills(directory)
    for skill in skills.values():
        name = skill.frontmatter["name"]
        for f in skill.files:
            is_main = f.uri == skill.uri
            common = {
                "uri": f.uri,
                "name": name if is_main else f"{name}/{f.path}",
                "description": skill.frontmatter["description"] if is_main else None,
                "mime_type": f.mime_type,
            }
            if f.mime_type.startswith("text/"):
                mcp.add_resource(TextResource(text=f.content.decode("utf-8"), **common))
            else:
                mcp.add_resource(BinaryResource(data=f.content, **common))
    mcp.add_extension(SkillsExtension(skills))
    return list(skills)
