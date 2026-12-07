# sKKills

Personal agent skills for code cleanup review and producing 3D game assets. Each skill carries something an agent would not do by default: personal policy, specialist references, or bundled scripts and templates.

All skill identifiers and folders use the personal **`kk-` namespace**.

## Choose a skill

| Skill | Use it for |
|---|---|
| [kk-cleanup-review](kk-cleanup-review/SKILL.md) | Only when you type `/kk-cleanup-review`: check the current changes for AI slop and fix it, or name a feature or module for a review-only cleanup audit |
| [kk-3d-modelling](kk-3d-modelling/SKILL.md) | Only when you ask for Tripo: generate individual 3D game assets with Tripo, then clean up, texture, rig and export them in live Blender from Claude Code (Tripo and Blender MCP plus computer use), from an approved reference to a validated GLB |

Install only the skills you need. Retired variants, such as the Codex parallel-worker 3D modelling skill, live in [archive/](archive/README.md) and are not validated or installed. General engineering practice (implementation, correctness and security review, release, operations) is left to the agent and its built-in commands such as Claude Code's `/code-review` and `/security-review`; `kk-cleanup-review` covers only slop and maintainability. Its commit hook was removed on 2026-12-07: if you installed it, delete the `review_gate.py` entry from your Claude Code settings **before** updating, or the missing script will block Bash commands. Earlier lifecycle, project-bootstrap, distribution and SEO skills were removed; the [evaluation record](docs/evaluation-results.md) says why and how to restore them.

## Install

From this checkout, install through the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add . -g
```

Choose the skills and agents in the install flow; `-g` makes them available across your projects. Omit it for a project-local installation. If you installed skills that have since been removed or renamed, delete the obsolete copies so they do not keep triggering. A remote install uses the version published in the remote repository, so local changes must be published before they appear there:

```bash
npx skills add Sullivansome/sKKills -g
```

## Validate

Use Python 3.9+ in a local environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/validate_skills.py
.venv/bin/python -m unittest discover -s tests -v
```

Each skill includes realistic prompts, expected outcomes, and grading expectations in `evals/evals.json`; the validator prints the current case count. [Routing cases](evals/routing.json) check which skill should lead a request, including requests that no skill in this collection should take. The validator checks namespace, metadata, resources, grading expectations, routing labels/coverage, and workflow YAML. It does not run agent evals. The [evaluation record](docs/evaluation-results.md) separates these structural checks from observed skill behavior.

The [validation workflow](.github/workflows/validate.yml) runs the same commands on Linux and macOS after pushes to `main` and on pull requests.

When adding a skill, keep its trigger distinct, include only instructions that change the agent's decisions, and validate a realistic case with and without the skill. Avoid adding a new skill when a focused reference in an existing one is sufficient.
