---
name: kk-3d-modelling
description: Build or revise individual 3D game assets (props, weapons, characters, vehicles, modular kit pieces) in a live Blender session, from a user-approved reference image through blockout, geometry, UVs, materials, textures and rig to a validated GLB plus editable .blend. Use whenever the user wants a 3D model made, remodelled, rigged, textured or exported for a game, including from a concept image or character turnaround, even if they don't mention Blender or MCP. Not for engine import, level placement, runtime materials or game logic.
---

# 3D modelling in Blender

Model one asset at a time in the user's running Blender through the Blender MCP server:
`execute_blender_code` for changes, `look` to see results, `get_scene_info` for counts and
sizes. Use computer use only for the Blender window itself: setup, dialogs, errors.

## Connect

1. Call `get_addon_status`. If it fails:
   - `claude mcp list` has no `blender` entry → ask, then
     `claude mcp add blender --scope user -e DISABLE_TELEMETRY=true -- uvx mcp-for-blender==2.2.4`
     and have the user start a new session.
   - Blender closed or addon server stopped → open Blender, press `N` in the viewport,
     **MCP for Blender** tab → **Start MCP Server** (computer use, or ask the user).
     Addon missing: `uvx mcp-for-blender==2.2.4 install-addon`.
2. Before any change, read `bpy.data.filepath` and `bpy.data.is_dirty`. If the connected
   Blender holds unsaved or unrelated work, stop and ask; offer a dedicated Blender with a
   new file in the asset folder.
3. Work in a scene and collection named after the asset. Never reset the session, open a
   file over it, purge globally or change preferences. Don't use headless Blender.
4. One writer per Blender: subagents share this connection, so don't model from several at once.

## Asset folder

```
<asset>/
  reference_approved.png  APPROVAL.md  brief.md
  checkpoints/INDEX.md  checkpoints/<phase>/rNN/
  <asset>.blend  export/<asset>.glb  previews/  textures/  REPORT.md
```

## Phases

Save a checked checkpoint after each phase. If a phase doesn't apply, note why.

| Phase | Done when |
| --- | --- |
| 01 Brief | Dimensions (m), orientation, pivot, anchors, movement, and an explicit runtime budget (tris/materials/textures) or "review asset, no budget". Image maps declared by purpose. Reference approved. |
| 02 Blockout | Silhouette, proportions, scale, pivot and footprint match the reference views. |
| 03 Geometry | Shapes, moving parts, topology, shading, attachment points; collision mesh if briefed. |
| 04 UVs | Checker shows no bad distortion, seams or overlaps; texel density usable. |
| 05 Materials | Colour, roughness, metalness, transparency/emission correct under review lighting. |
| 06 Textures | Maps placed, correct colour space and resolution, bound to the right slots; sources kept. |
| 07 Rig | Rig, weights, pivots and sockets deform or move correctly in test poses; briefed clips work. |
| 08 Export | GLB validated, previews compared with the reference, `REPORT.md` written. |

**Reference approval.** Show the exact image to the user and wait for explicit approval
before any Blender change. Re-show after every revision. Save it as
`reference_approved.png` and record the source and approval in `APPROVAL.md`. For
turnarounds, first check that the views share scale, pose and ground line.

**Views.** Compare front, left profile and back orthographic views for characters and
detailed props (fewer for simple symmetric props), plus a three-quarter view. Fix the
largest differences from the reference first. Keep `look` images small (`max_size`).

**Sources.** Imported (`search_assets`/`import_asset`) and generated (`generate_3d`)
meshes are fine if they fit the brief; record source and licence. Ask before
`generate_3d` because it may cost a credit. Look shader nodes up by type, not name.

## Checkpoints

- Per phase: write `checkpoints/<phase>/rNN/` with an asset-only blend
  (`bpy.data.libraries.write()`, images packed) and add a line to `INDEX.md`: parent,
  scene, inputs, evidence, result.
- Redo: append the asset scene from the checkpoint before the phase into a fresh scene,
  record the new parent, keep old revisions, and rerun every later phase.
- A new session resumes from the latest valid entry in `INDEX.md`.

## Export and deliver

- Export with `use_selection=True` and `use_active_scene=True`.
- Validate the file, not the scene: `python3 <skill-dir>/scripts/inspect_glb.py export/<asset>.glb`
  (roots, nodes, triangles, materials, texture sizes, skins, animations).
- Deliver the blend, GLB, front and three-quarter previews, checkpoints and `REPORT.md`
  with the `inspect_glb.py` numbers, dimensions, budget met or not, deviations and
  asset sources. Show the previews beside the reference to the user.
- Engine import, scenes and manifests are out of scope; keep edits in the asset folder.
