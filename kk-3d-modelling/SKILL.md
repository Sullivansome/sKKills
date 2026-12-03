---
name: kk-3d-modelling
description: Generate a 3D game asset (prop, weapon, character, vehicle, modular kit piece) with Tripo and finish it in a live Blender session, from a user-approved reference image through Tripo generation, cleanup, UVs, materials, textures and rig to a validated GLB plus editable .blend. Use ONLY when the user explicitly asks to model, generate, rig or texture a 3D asset with Tripo (e.g. "model this with Tripo", "use Tripo for the crate"). Do not use for 3D modelling requests that don't mention Tripo, for plain Blender work, or for engine import, level placement, runtime materials or game logic.
---

# 3D modelling with Tripo and Blender

Only run this workflow when the user asked for Tripo. If a 3D request doesn't mention
Tripo, don't use this skill.

Model one asset at a time: Tripo (the `tripo` MCP server) generates the base model, then
the user's running Blender, through the Blender MCP server, cleans it up, checks it and
exports it: `execute_blender_code` for changes, `look` to see results, `get_scene_info`
for counts and sizes. Use computer use only for the Blender window itself: setup,
dialogs, errors.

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
  tripo/TASKS.md  tripo/<task>.glb
  <asset>.blend  export/<asset>.glb  previews/  textures/  REPORT.md
```

## Phases

Save a checked checkpoint after each phase. If a phase doesn't apply, note why.

| Phase | Done when |
| --- | --- |
| 01 Brief | Dimensions (m), orientation, pivot, anchors, movement, and an explicit runtime budget (tris/materials/textures) or "review asset, no budget". Image maps declared by purpose. Reference approved. |
| 02 Tripo | Tripo model generated from the approved reference, downloaded to `tripo/`, imported; silhouette, proportions, scale, pivot and footprint match the reference views. |
| 03 Geometry | Cleanup: shapes, moving parts, topology, shading, attachment points; collision mesh if briefed. |
| 04 UVs | Checker shows no bad distortion, seams or overlaps; texel density usable. |
| 05 Materials | Colour, roughness, metalness, transparency/emission correct under review lighting. |
| 06 Textures | Maps placed, correct colour space and resolution, bound to the right slots; sources kept. |
| 07 Rig | Rig, weights, pivots and sockets deform or move correctly in test poses; briefed clips work. |
| 08 Export | GLB validated, previews compared with the reference, `REPORT.md` written. |

**Reference approval.** Show the exact image to the user and wait for explicit approval
before any Tripo generation or Blender change. Re-show after every revision. Save it as
`reference_approved.png` and record the source and approval in `APPROVAL.md`. For
turnarounds, first check that the views share scale, pose and ground line.

**Views.** Compare front, left profile and back orthographic views for characters and
detailed props (fewer for simple symmetric props), plus a three-quarter view. Fix the
largest differences from the reference first. Keep `look` images small (`max_size`).

**Sources.** The base mesh comes from Tripo. Supporting meshes from `search_assets`/
`import_asset` are fine if they fit the brief; record source and licence. Look shader
nodes up by type, not name.

## Tripo

Tripo tasks spend the user's credits: state the tool and its estimated cost and get a yes
before each generation (one approval may cover a stated batch).

1. Reference in: a local image goes through `tripo_create_image_upload_grant`, then the
   signed HTTP PUT, then pass `upload_grant.object_key`. Use `tripo_image_to_model` for one
   view, `tripo_multiview_to_model` for an approved turnaround, `tripo_text_to_model` only
   when the user wants no reference image. Pass the user's prompt text verbatim.
2. Use one stable `idempotency_key` per intent (e.g. `<asset>-generate-r01`); a changed
   request needs a new key. Poll `tripo_get_model_task` to terminal success before reading
   `task.model_ids`. Log task ID, key, tool and parameters in `tripo/TASKS.md`; never log
   signed URLs, upload grants or object keys.
3. Deliver with `tripo_get_model_asset`: download `model_url` to `tripo/<task>.glb` (no
   export quota). If Blender's glTF importer rejects it (`EXT_meshopt_compression`), use
   `tripo_export_model` to FBX with `texture_packaging="embedded"`, then
   `tripo_get_model_export`.
4. Import into the asset scene, scale from the world bounding box to the briefed metres,
   set pivot and ground contact, then compare views as in 02.
5. Tripo post-processing is optional and also costs credits: `tripo_smart_low_poly_model`
   or `tripo_remesh_model` to hit a triangle budget, `tripo_texture_model` /
   `tripo_generate_pbr` for maps, `tripo_rig_model` and `tripo_retarget_model` for
   characters. Run them on the Tripo model before import, or note why Blender did it
   instead. A regenerated model starts a new 02 revision.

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
  with the `inspect_glb.py` numbers, dimensions, budget met or not, deviations, asset
  sources and the Tripo task IDs used. Show the previews beside the reference to the user.
- Engine import, scenes and manifests are out of scope; keep edits in the asset folder.
