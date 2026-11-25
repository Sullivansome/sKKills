# Archived skills

Skills kept for reference but no longer maintained or installed. The validator and CI skip this folder.

| Skill | Archived | Why | Replacement |
|---|---|---|---|
| [kk-delegate-3d-modelling-codex](kk-delegate-3d-modelling-codex/SKILL.md) | 2026-11-25 | Launched parallel Codex CLI modellers, each with its own Blender process and MCP endpoint. The Codex subscription ended. | [kk-3d-modelling](../kk-3d-modelling/SKILL.md) for Claude Code, one asset at a time |

The Codex variant's helpers still run on their own if needed:

```bash
python3 -m unittest discover -s archive/kk-delegate-3d-modelling-codex/tests -v
```
