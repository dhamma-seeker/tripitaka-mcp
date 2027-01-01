# Tripiṭaka MCP — Claude Skills

Reusable skills for AI clients that use Tripiṭaka MCP. Each folder here is one skill in the [Agent Skills](https://agentskills.io/) format: a `SKILL.md` plus any files it refers to.

## Available skills

| Skill | Activates on | Purpose |
| --- | --- | --- |
| [`tipitaka-research`](tipitaka-research/SKILL.md) | Buddhist scripture / Pāli Canon / dhamma research questions | Multi-tool workflow: clarify → verify coverage → search → drill into suttas → cite with URLs |

## Use

### From the server

The MCP server serves every folder here through the Skills extension ([SEP-2640](https://github.com/modelcontextprotocol/modelcontextprotocol/pull/2640), `io.modelcontextprotocol/skills`). A client that supports it finds the skill on connecting, with nothing to install. Clients without it can still read `skill://tipitaka-research/SKILL.md` as an ordinary resource.

### As a local copy

For one project:

```bash
mkdir -p ~/<your-project>/.claude/skills
cp -r skills/tipitaka-research ~/<your-project>/.claude/skills/
```

For all projects:

```bash
mkdir -p ~/.claude/skills
cp -r skills/tipitaka-research ~/.claude/skills/
```

Restart the client. The `description` in the frontmatter decides when the skill activates. A local copy does not update itself, so copy it again after an upgrade.

## Adding a skill

Create `skills/<name>/SKILL.md` with `name` and `description` in the frontmatter. `name` must equal the folder name, or the server refuses to start. `scripts/test_parallels_skills.py` checks what the server publishes.

## Why ship this with the MCP server

Tipiṭaka research has a specific shape — clarify scope, verify coverage, multi-tool workflow, scholarly caveats — that we have proven works empirically through Claude Desktop testing. Without the skill, every user has to rediscover this workflow on their own. With the skill, any client that supports skills picks it up automatically.

The skill encodes lessons learned from real testing sessions, including:

- The DN 22 `Ānāpānapabba` case (canonical Pāli puts topic terms in section markers, not teaching content)
- The AN 10.7 hallucination case (always verify before claiming)
- Cross-reference URL surfacing (rendering as markdown clickable, picking primary source by user language)
- Tiered scope offering when "all of X" is requested

Update this skill whenever a new pattern emerges from production usage.
