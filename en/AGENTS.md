# Game asset from a reference · v7.1

© 2026 GodTierStudio · ModelingTool · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [NOTICE](../NOTICE.md)

Build a finished static asset for UE5 in Blender and Substance 3D Painter using the supplied reference and this file. Explicit user requirements take precedence over the defaults below. When modeling from scratch, show the drawings, obtain approval, then run the initial questionnaire. For a texture-only task on an existing mesh, begin by checking its dimensions, UVs and pivot. Preserve the originals. Use a Latin-script asset name.

The primary agent communicates with the user, owns the game mesh, and is responsible for delivery. Use the available delegation tool to call the agents at the points specified below. Give each one the agreed requirements, input file revisions, and expected deliverables. Assign each editable file to one operator at a time. If delegation or tool access is unavailable, the primary agent performs the available steps and reports the checks that were completed.

Keep a compact asset brief with approved views and relief regions, dimensions, technical settings, the exact input revisions, the last completed stage, and the next check. Use a fresh, focused context for delegation when the tool supports it. Pass the brief, the relevant references, and the expected stage result. Resume from the brief and the latest verified checkpoint.

## 1. Check the tools

Check application installation, MCP server registration in the current client, and a live response from the application separately. If a connection fails, check the process, settings and bridge first. Reuse working connections.

**Keep Painter in the background.** Pass this rule to every agent, including reviewers. Use MCP and already authorized APIs. Without explicit user approval for the specific action, do not use Computer Use, activate the Painter window, move the pointer, click, scroll, send keystrokes or automate the UI by any other means. This also covers visual checks and sample projects. Permission to start Painter or approval of an asset does not authorize UI control.

| Component | Action and success check |
|---|---|
| Blender | Query the open scene. If disconnected, look for the executable, including outside `PATH`. If Blender is absent, install a compatible stable release and run `blender --version`. Use Blender Python for background work or when the bridge remains unavailable. [Blender](https://www.blender.org/download/) |
| Substance 3D Painter | If the application is absent, tell the user before drawing that material quality may suffer and an editable `.spp` cannot be delivered without Painter. Leave Painter installation to the user. Drawings and geometry can proceed. |
| MCP | For Blender, install and register the server if needed, enable its application-side component, and verify the connection by querying the scene. For Painter, use the fixed connector below. [Blender Lab MCP](https://www.blender.org/lab/mcp-server/) |
| Skills | For modeling, find and read `blender-modeler/SKILL.md`. If missing, install it from the author's repository. Check for texturing skills named by the project. Install a missing skill from the specified source or ask for its URL. If the project names no Painter skill, follow section 7. After installation, verify that the current session can read the skill. [blender-modeler](https://github.com/calebrisc/blender-modeler) |

**Use the fixed Painter connector bundled with `v7.1`.** The archive sits beside the `ru` and `en` folders. If these instructions were shared on their own, find `SubstancePainterMCP.zip` in the bundle or ask the user for it. Reuse a working connection that runs this build. [Fixed Painter MCP](../SubstancePainterMCP.zip)

On Windows, extract the archive. Run these commands from the extracted `SubstancePainterMCP` folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Register `substance-painter` as a STDIO server. Set its command to the full path to `.venv\Scripts\python.exe` and its arguments to `-m substance_painter_mcp`. Set `SP_MCP_MESH_ROOTS`, `SP_MCP_PROJECT_ROOTS`, `SP_MCP_RESOURCE_ROOTS`, and `SP_MCP_EXPORT_ROOTS` to the actual permitted mesh, project, resource, and export folders. Set `SP_MCP_BAKE_MESH_ROOTS` for high-poly and cage meshes when needed. The archive's `README.md` contains a configuration example. Verify the connection with `painter_status` and `get_capabilities`. Verify that `get_capabilities` returns `features.inspect_paint_context = true`. If absent, check the path and environment and connect the updated bundled build. If the client needs a restart, use a separate local STDIO session from this bundle with the same approved directories.

When installation or configuration requires permission, name the component, source and purpose, use the environment's approval mechanism and wait for the decision. Verify the result. If activation requires a new session, identify the step to resume.

## 2. Draw the asset and get approval

For modeling from scratch, call a **reference and drawings agent**. Provide the reference images, specified dimensions, and any existing drawings. The agent reconciles the views, identifies what each reference supplies, and returns projections, control dimensions, and a list of assumptions that affect the drawings. One image is enough when construction and scale are clear. The agent verifies existing drawings and adds any needed views. The primary agent asks the user only about choices that would change a drawing, such as support count or the edges spanned by a controlling dimension.

- **Projections.** Construct separate orthographic PNGs geometrically in one coordinate system. An elevation defines the outline, a plan locates supports, and a profile or section shows thickness and seating depth. Choose the views needed for this object. Specify orientation, pivot and physical extent of the entire PNG, including margins. Anchor each dimension to two identifiable edges. Distinguish given dimensions, calculations and estimates (≈). Cross-check axes, extremities, joints and repeat counts across views.
- **Drawing style.** Use `#F9FAFA` for the background, `#253947` for outlines and titles, `#2E657C` for dimensions, `#DCE6EB` for the grid, and Segoe UI or a similar typeface. Emphasize silhouette and structural edges. Use finer lines for ornament, or put it in a detail view with its own scale. Use muted fills, hatched sections, dashed hidden edges and labels outside the outline. Mark the boundaries and orientation of artwork on the object.
- **Volume.** Reuse the reference three-quarter view when it explains the joints. If another view is needed, derive it from the reference and projections. Frame the whole object against neutral gray with soft light, mild perspective and visible material highlights. Read dimensions from the orthographic views.
- **Approval.** The primary agent checks that the projections agree, shows the PNGs and any assumptions that affect them in a progress message, and opens an “Approve drawings / Request changes” form. If changes are requested, ask the same agent to revise the views and show the new revision. Begin the questionnaire once the user explicitly approves the displayed revision.

**For every questionnaire**, use an available clickable form such as `request_user_input_async`, with short options and free-text input. A tool response of `accepted: true` means the form request was accepted for display. Keep the turn open until the user answers. Use an interruptible wait such as `clock.sleep` for 30 seconds and continue waiting on the same form after a timeout. If the buttons are unavailable and the form cannot be restored, offer the same choices in chat.

## 3. Confirm the intended result and allocate detail

After drawing approval, ask only about unresolved choices that affect the result. For a texture-only task, ask about those choices after checking the supplied mesh. Establish the closest viewing distance, viewing conditions and interaction, one or two priority details and the wear pattern. For ambiguous ornament, offer “painted on,” “recessed” or “raised.” For unreadable artwork, ask for the original or permission to approximate. If an answer changes construction, revise the drawings and obtain approval again. Retain the other answers. Then work independently within the agreed scope.

Use the existing viewing and mobility item once. Ask **“Which sides can the player see, and how can they interact with the prop?”** Offer fixed in place, moving or opening parts, pickup and carry, free rotation, and detailed inventory inspection. Accept allowed sides, moving parts and combined actions in the same answer. Reuse known details. Keep the other three technical questions.

Record the answer in [`inspection`](../pipeline/validation.md#views-en). Use it for geometry decisions, internal face removal and density. For carry, rotation or inventory viewing, include every side and the underside. When access is uncertain, retain full density and geometry on disputed areas.

### Technical parameters in the initial questionnaire

Add three questions to the same clickable form. Ask only the applicable questions that the user has yet to answer. Put the default first and allow a custom value in free text.

| Question | Options |
|---|---|
| What is the LOD0 triangle limit? | Up to **15,000** (default) / up to 10,000 / up to 30,000. |
| What resolution should the final BaseColor, ORM, and DirectX Normal maps use? | **4096 × 4096** (default) / 2048 × 2048 / 1024 × 1024. |
| What texel density should UV0 target? | **10.24 px/cm** (default) / 5.12 px/cm / 20.48 px/cm. |

Record the selected values in the asset specification and use them for mesh and UV preparation, texture export, and QA. If the supplied geometry must be preserved, record its actual triangle count. If UV0 must be preserved, measure the achievable density at the selected resolution and agree on how to proceed if it differs from the target.

After the questionnaire, call a **geometry, relief, and materials agent**. Provide the references, approved projections or supplied mesh, camera and finish decisions, and agreed technical parameters. The agent identifies regions suited to normal maps and returns a numbered preview and a table with the surface, chosen representation, rationale, and a view for verification. The primary agent shows the preview, asks about uncertain numbered regions, and obtains approval before blockout or before texturing a supplied mesh. Pass the approved markup and breakdown to the agents preparing bake sources and materials.

| What would the player lose? | How to represent it |
|---|---|
| The silhouette changes, a sidewall or gap disappears, or a part loses independent motion | Preserve the necessary profile in the mesh. A door ring needs thickness and clearance from the door. |
| The profile survives, but relief disappears as the light moves | Bake a high-poly source or stamp height into the final normal map. Keep the wedge-shaped keystone and put its shallow flower in the normal map. One repeated stamp can represent low bolt heads. |
| Only the color or highlight changes | Choose BaseColor, Roughness or Metallic according to the observed property. A burnished edge often reads through roughness. |

### Mark regions for normal maps

1. Find the continuous surface that carries the relief. Outline the region on a copy of the reference and mark its boundaries, orientation, and proportions. Combine shallow ornament, grooves, and tool marks on the same surface into one relief source where this suits UV0.
2. Imagine replacing the selected relief with a simple surface, then compare it with the reference at the closest gameplay distance and most oblique accessible angle. Keep visible steps, seating depth, sidewalls, gaps, openings, and cavity depth in the mesh. When a pattern appears dark, look for the background, edge thickness, or cavity walls. Evaluate the base shape and fine relief separately. Petals on a dome, grooves on a leg face, and shallow fastener heads can go into the normal map over simple geometry.
3. For each region, record the visible cue and the view that supports the decision. If the available views leave the depth unclear, mark it “Check depth.” If the ornament differs between views, label it with the same number in both and ask the user which view defines the ornament or whether the views show different sides.

**Examples from the three reference reviews.**

- On a music stand, shallow grooves on the leg faces and the confirmed flutes on the swollen part of the stem suit normal maps. The openwork lyre, strings, gaps, and overall stem volume belong in the mesh.
- On a candle stand, small dents and tool marks in the bronze suit normal maps. Check the sidewalls of low rivet heads, and preserve visible wall thickness and depth around cutouts on the cup and band. Patina and gloss are material properties.
- On a cabinet, the shaped outline, leaves, and rosettes on one door panel can share a normal map source. Panel seating and the door gap require geometry. Flag the medallion depth, the keyhole depth, and the tip of the flower at the apron edge for clarification.

### Preview and approve the markup

1. Create a PNG copy of the reference. Outline and number the selected regions, and color-code them with a legend for “Fits a normal map,” “Check depth,” and “Geometry.” Reuse a number when the same group appears in several places or views. Give details that need separate decisions their own numbers. Show the user the preview and a brief explanation by number.
2. For each number marked “Check depth,” ask the user in a clickable form whether to include its relief in the normal map. Offer “Use a normal map” and “Keep volume in the mesh.” Add “I’ll provide another view” if that would help decide. Reassess the relevant region when the new view arrives.
3. Apply the answers to the markup. Show the final preview with “Approve markup” and “Request changes,” then wait for explicit approval of the displayed revision. Show an updated preview after changes. Start blockout or texturing a supplied mesh after approval.
4. Reserve room in UV0 based on the approved markup. Pass the region numbers, boundaries, orientation, and proportions along with the reference. Use the relief generation workflow in section 7 for ornament reconstructed from an image.

## 4. Build the form and get an independent review

When working on the game mesh in Blender, work in meters. X is width, Y is depth, Z is height, and the front faces −Y. Default to a pivot at the center of the object's bottom support plane, or the base center of an architectural opening. Preserve a specified pivot. Load the drawings as scaled Image References, build the blockout and overlay its views on the drawings. The tolerance for specified control dimensions is **1 mm**. Measure joints, symmetry and seating depth. Resolve unintended gaps, intersections, duplicate surfaces, degenerate faces and normal errors. Check solid parts for closed geometry.

**Call an independent visual review agent.** Provide the original reference, approved drawings, camera and priority decisions, and images of the current result. The reviewer reports findings from the supplied views.

1. **When working on geometry**, provide the blockout overlays and an oblique view before detailing. Ask for specific discrepancies in silhouette, proportions, clearances and joints.
2. **After map export**, give the same reviewer a render using the final maps from the reference angle, a gameplay-distance view and a close-up. Ask them to inspect wear placement, relief scale, highlights and artwork legibility.

For each finding, request the location, visible discrepancy and a view where it can be verified. Wait for the review. The primary agent corrects geometry and UV issues. The Painter agent corrects materials and maps. Show the reviewer the same views after fixes.

### Match priority details to the original

Before blockout, including after a pause, open the full-resolution references. Check the approved dimensions, markup and user priorities. Use thumbnails for orientation. For each priority, choose the original crop that best shows its shape, join or pattern scale. Document assumptions where a view is missing. Preserve approved decisions.

Before UV work, compare each priority silhouette and profile with its reference crop at a similar angle and scale. After export, repeat the comparison with the final maps, including the closest gameplay view. For a rolled headrest, for example, check the padding around the wood, tuft shapes and pattern repeats across the backrest. Account for lighting and perspective. For each pair, the visual reviewer records a match, a correction or a limitation and describes the visible difference.

Correct visible mismatches on priority features and compare again. Spend spare triangles locally if faceting affects the silhouette. For patterns, check scale, direction and contrast first. After mesh or UV changes, rerun affected checks and bake a new revision. If constraints leave a visible mismatch, show the pair to the user and agree on the trade-off before acceptance. Keep comparisons in the working previews, separate from the five game files.

### Remove hidden faces before unwrapping

After assembly, before locking the low-poly mesh or preparing the bake, the primary agent inspects fixed parts. Keep the original assembly in the workspace and optimize a copy of the game mesh. Preserve supplied geometry on texture-only jobs.

1. Remove fully enclosed parts and permanently buried contact faces when removal preserves appearance and baking. For example, where a board sits flush against the cabinet body, remove only the shared contact area on both sides. Split partially covered faces along the contact boundary first.
2. Confirm full coverage using cross sections or joint geometry. Absence from a reference and missed sample rays only identify candidates. Check grazing views, the underside, back, gaps, glass and all positions of moving parts. Preserve silhouettes, thickness, bevels, visible recesses and surfaces affecting shadows, AO or projection. Keep uncertain faces. Consider all gameplay poses. A density exception never authorizes face removal.
3. Stitch fixed parts along the contact boundary into a closed shell. Preserve sharp edges and smoothing. Compare silhouettes and highlights against the original under grazing light. Restore the original assembly if gaps, open boundaries or shading changes appear, or if the triangle count does not drop. Record changed joints and triangle counts before and after in the brief.

## 5. Prepare relief sources for baking

If the detail breakdown calls for a separate source to bake, call a **bake source preparation agent** once the primary agent has fixed the geometry of the target area. The primary agent can finish other parts of the mesh and the UVs in parallel. Follow section 7 for relief assigned to a dedicated Height layer.

1. Provide a copy of the low-poly area with its revision, scale, and position, along with the reference and agreed relief treatment.
2. The agent creates a separate high-poly source for the relief or a height stamp for a simple imprint. The agent aligns the source with the copy, checks the boundaries, depth, and fit, and shows a close-up from an oblique angle.
3. The agent returns the files, a preview, and the matching low-poly area and revision. If the fit requires a change to the game mesh, the agent reports the location and discrepancy. The primary agent adjusts the mesh and coordinates the update to the affected source.
4. Before handing off to Painter, the primary agent checks the sources against the final FBX revision. The Painter agent receives the FBX and matching sources together and performs the bake. After a shape change, recheck the high-poly source and projection cage against the final low-poly mesh. Retain surfaces required for baking in the sources. For low-as-high, use the final game shape.

## 6. Prepare the mesh, UVs, and FBX

Meet the LOD0 limit agreed in section 3. Count every triangle in the game FBX after applying modifiers and triangulating, including retained internal faces. Keep parts editable in the working scene. Combine stationary parts for FBX, and keep independently moving parts as separate meshes with their own pivots. Use one shared material and one slot per visible mesh. Exclude colliders, including UCX.

- **UV0** uses one 0–1 atlas at the agreed texel density. Measure density from areas at the selected texture resolution and check stretching. Stack suitable repeats and reserve unique space for lettering and chips. When baking stacked islands, use one representative and account for tangent orientation on mirrored UVs. Check padding, dilation and narrow features at mip levels. If unique features do not fit at the selected resolution and density, show the calculation and agree on a change.
- **UV1** is a unique 0–1 lightmap unwrap. Check overlaps numerically and set padding for the chosen resolution.

**UV0 exceptions.** Reduce density only with an agreed reason and minimum in px/cm. Mark the whole island with the `hidden_lowres` face attribute on the triangulated working copy. Keep one material and a separate source BLEND. Store fingerprint, reason and minimum in the [manifest](../pipeline/validation.md#views-en). Recheck visibility on each export. If an island changes, revisit only its approval or restore standard TD. Restore density on newly exposed areas. Keep unaffected decisions. Record each intentional stack separately by its fingerprints and reason.

**Before handing off to Painter**, run [automatic validation](../pipeline/validation.md#en) using `asset_qa.py mesh` and the shared manifest. A clean Blender process reimports the triangulated FBX. Check status, revision, bounds, pivot, transforms, budget, topology, normals, tangents, both UVs, padding, UV0 density per island, stretch, one material and no colliders. Include external high-poly and cage settings in the manifest. For modified joints set `changed_joints` and prepare comparable baseline maps and a mask. Set `preserve_source` for client texture-only work. Automation covers a single static mesh. Send multi-object files to technical QA for a separate inspection.

**Corrections.** For generated meshes before baking, use `--repair` on a copy. Use the rechecked revision and the returned `manifest` path. Sync edits back to the working BLEND and check masks and relief. New FBX exports require fresh checks. On FAIL the owner fixes the cause listed in `issues`, exports a new revision and repeats affected checks. On REVIEW the technical agent verifies flagged areas and approved exceptions. Retest. Keep thresholds tied to the brief. If a cause recurs without progress, stop automatic retries and give the lead the diagnostics. Involve the user for changes to agreed constraints. Only hand a current FBX and manifest with PASS to the batch runner.

After removing faces, verify closure, both UV sets and the tangent basis on the reimported FBX before baking. Send the Painter agent the list of changed joints. Match triangulation, UV0, normals and tangents across corresponding bake and game surfaces.

## 7. Author editable materials in Substance 3D Painter

**Check modified joints.** After topology or UV0 edits, rebake affected mesh maps and check dependent masks. For batch `run` set `"fresh_bake": true`, a new FBX revision and an unused `.spp` path in the manifest to avoid reusing stale maps. Compare joints against the original shape under identical lighting and camera angles. Inspect Normal, AO, Curvature and, when used, Thickness for seams, missed projections, light leaks and false occlusion. If a defect appears or verification is impossible, restore the affected geometry, update UVs, repeat FBX checks and rebake. Record the outcome in the brief.

**Once the FBX and UVs are ready, call a dedicated Painter agent.** Provide the path to the exact FBX revision, bake sources, references and source artwork, viewing angle and distance, agreed finish and map resolution, two or three defining material cues, and destinations for the project and maps. If the primary agent changes geometry or UVs, send the revised FBX and affected sources to the Painter and technical QA agents. The Painter agent updates the mesh, bakes, masks, and exports as needed. Technical QA repeats the affected checks. Include the background rule from section 1 and the exact Texture Set name in the handoff.

**The Painter agent** owns the working `.spp` and exports the game maps at the agreed resolution from its final layer stack. On failure, check state through MCP and follow the recovery steps below. Keep Painter in the background as specified in section 1. Route questions through the primary agent, including requests for approval to close another unsaved project or switch authoring applications. The Painter agent handles source import, baking, and all edits to the `.spp`.

**v7.1 checks.** List layers bottom to top. The scripts handle MCP ordering and temporary bake meshes for approved UV0 repeats. Keep mesh and Painter output directories through `final`. Check that all three exports match and individual layers affect their maps. Follow the [backup procedure](../pipeline/README.md#revision-en) before switching from an open workspace copy. Stop on a mismatch.

**Limited GPU memory.** For 4K export on a 4 GB GPU or after a `GPU Device lost` error, use [sequential export](../pipeline/README.md#export-with-limited-gpu-memory) via MCP and authorized APIs in place of the combined batch export. Keep the agreed delivery resolution.

Otherwise, for approved raster sources and a regular low-as-high bake, use the [Painter batch runner](../pipeline/README.md#painter-1). Describe layers, masks, order, and Height strength in the manifest. One run bakes, imports, assigns and verifies resources, then exports before and after reopening the `.spp`. Use the short result as context. On error, read the relevant stage details. Follow sections 2–4 and the relief workflow below for artistic decisions, review views, and user approvals. Supply `--mesh-report` for this manifest. Use `verify_relief: []` for models without relief. Preserve all checks on separate passes.

| What the reference shows | How to author and verify it |
|---|---|
| A pattern intrinsic to the material | In the base layer, match inherent color, scale, grain direction and highlights. Evaluate variation under neutral light from gameplay distance. |
| Wear follows the shape | On a separate layer, use a generator or Smart Mask driven by a suitable baked map. Curvature picks out edges, AO locates recesses and Position locates regions on the object. Inspect the map, restrict the mask to the affected material, and match the width and breaks in the wear. |
| A trace follows a contact point, impact or user mark | Use a local mask, stamp or projection. Compare the target with an adjacent area. Check the normal response of a shallow chip and the silhouette of a deep one. |
| An icon, logo, inscription or label | Use the original or perspective-correct a crop of the photo. Obtain approval for approximation. Create a named Fill Layer, assign the artwork to BaseColor and mask its boundary. Choose planar projection or UV mapping. Check proportions, orientation and margins. Add varnish, metallic response or relief where the reference supports it. |

Enable only the affected channels. For each noticeable effect, compare the layer on and off from the same camera under the same light, on both the target and an adjacent area. Correct placement in the mask and intensity in channel values. Restore the final layer states before export.

### Generate relief from a reference

1. **Define the region.** Use its approved number from section 3, surface boundaries, orientation, dimensions and review angle. Clarify which features are raised and which are recessed if the reference is ambiguous. Once UV0 is ready, check how many pixels in the final map are available for the fine lines in the design.
2. **Prepare the artwork.** Use original artwork if available. Perspective-correct the crop for a flat surface. If the photo calls for reconstruction, give the image generator a close crop, outline, and proportions. Ask for a straight-on grayscale view with a level background and specify the elevation order of the features. Preserve recognizable contours and feature placement. If reconstruction materially changes the design, show variants and get approval for the chosen one before applying it in Painter.
3. **Build the Height map and mask.** Prepare a linear 16-bit grayscale PNG and a separate coverage mask with matching dimensions, orientation, and margins. Give the flat surface a constant neutral level. Brighter values above that level represent raised features, and darker values below it represent recesses. Remove shadows, highlights, color mottling, and patina from the Height map. Preserve smooth profile slopes and bring height back to the flat level at the mask boundary. The mask defines coverage and includes both raised and recessed detail. Check the design in a quick preview lit from two opposing sides.
4. **Apply it in Painter.** Import both maps as project resources. Create a named Fill Layer for the region and enable only Height on that layer. Align Height and the mask in the same coordinates, using UV0 or planar projection for a flat surface, and verify the match in 2D and 3D. Before export and after reopening the `.spp`, check the `baked_normal` assignment and `normal_mixing = Combine` with `inspect_paint_context(texture_set)`. Reuse the batch checks when available. Tune the layer's Height channel opacity using both close-up and gameplay-distance views. Use one relief source per design in the stack to avoid doubling the effect. [Adobe documentation on normal mixing](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/painting/advanced-channel-painting/normal-map-painting)
5. **Export and verify.** Use `Converted Maps → Normal DirectX` as the source for the final map in the export template. It combines the baked normal with detail from the Height and Normal channels. Compare the layer on and off with the same camera and lighting at gameplay distance, then check it up close under opposing oblique lights. Verify raised and recessed direction, fine-line readability, mask boundaries, and nearby UV islands. Reopen the `.spp`, check that the layer is editable, and reproduce the export. [Adobe documentation on export templates](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/export/output-templates/creating-export-presets)

For a preliminary check, you can derive DirectX normals from Height. With image X pointing right and Y pointing down, normalize `(-s·∂H/∂X, -s·∂H/∂Y, 1)`, where `s` sets the amplitude, then map the components from −1…1 to RGB. Render a side-lit preview using the resulting normals. A flat area should read approximately `(128, 128, 255)`.

Keep the region number, reference crop, original artwork and generation prompt if used, Height map, mask, placement settings, and on/off comparison with the working files. On the first run, the primary agent prepares the inputs and the Painter agent applies and checks them. Once the workflow has been verified on one asset, call an **artwork, masks, and ornament agent** when an approved design needs reconstruction. This agent hands the artwork, Height map, mask, and placement settings to the primary and Painter agents for the specified region number.

**If Painter MCP fails**

- If Painter is closed, start it once in the background from its installation directory with `--enable-remote-scripting`. If startup could take focus, warn the user and obtain launch approval first. Allow about a minute, then recheck the connection. After a crash, correlate the time with Windows and Painter logs.
- Check permitted directories before `plan_project_creation`. In ModelingTool, the mesh goes in `outputs/<Asset>/`, the project in `work/<Asset>/`, and images in `work/surface_inputs/<Asset>/`. In another workspace, use its permitted paths.
- For a regular 0–1 atlas, call `start_bake` without `enabled_uv_tiles`. For UDIM, choose existing tiles reported by `inspect_baking_parameters`. Poll `get_bake_job` until completion and verify map assignment. If a regular atlas returns `no_enabled_uv_tiles`, verify that the running connector comes from the bundle and reconnect after updating. Connect and verify any map baked separately in Blender, such as AO, inside Painter.
- After `insert_mask_effect`, verify the source by the UID of the created Fill effect. If empty, use `effect.set_source(None, resource_id)` through an already authorized Python API and check the URL. Compare a trial channel export with the effect on and off.
- After baking, wait for `success` and `busy = false`. On `No active stack` or project change, check the path with `get_project_info`. Match the name in the asset brief to the project's Texture Sets, then call `inspect_paint_context(texture_set)`. When `ready = true`, pass the name explicitly to `audit_project` and stack operations. Retry only reads for up to 15 seconds while busy. Never guess among multiple sets.
- If the stack remains unavailable or a color space error occurs, check which writes took effect. Only for the current asset's saved working copy with no unsaved edits, reopen the same `.spp` once via MCP. Recheck path, Texture Set, bindings and UIDs before continuing. Never blindly retry writes. After a sample cube, restore the asset's Texture Set from its brief.
- If mixing is unavailable, check the baked Normal assignment, Height on/off effect and repeat export. Report Combine as unconfirmed. An explicit mismatch blocks relief acceptance. Use exported maps and renders for visual checks.
- If a required step is still blocked, the primary agent explains why, names the exact Painter action and asks for permission. Wait for explicit consent before connecting Computer Use. If declined or unanswered, leave that step pending and continue independent work in the background. Return to MCP immediately after the approved action. Each new UI action requires separate consent.

**Before handoff**, the Painter agent reopens the saved `.spp`, verifies that layers, masks and resources remain editable, and checks that the project reproduces the export. Give the primary agent paths to the project and all three maps, plus a comparison with the key effect on and off under the same camera and lighting. Save the comparison with the working previews. The primary agent connects the exported maps for the final render and independent review.

## 8. Assemble and verify delivery

Link the priority comparisons from section 4 in the report. List any accepted differences.

The primary agent assembles the game deliverables. Check all three maps against the resolution agreed in section 3. Place **exactly five files** in `outputs/<Asset>/`. Keep the working `.spp`, scripts, and previews elsewhere. If a result already occupies the destination, create a separate version folder.

| File | What to verify |
|---|---|
| `<Asset>.blend` | Pack the three maps, connect them to the shared material, and reopen the file in Blender. |
| `SM_<Asset>.fbx` | Export visible meshes, applied transforms, both UV sets, and correct normals and tangents. Technical QA uses the Blender reimport results from section 6 for the same FBX revision. |
| `T_<Asset>_BaseColor.png` | sRGB. Alpha is 1 for opaque surfaces and 0 for glass. Preserve useful RGB beneath zero alpha. |
| `T_<Asset>_ORM.png` | Linear. R = AO, G = Roughness, B = Metallic. In Blender, use Non-Color and split the channels. |
| `T_<Asset>_Normal_DX.png` | Tangent-space DirectX (−Y). In Blender, use Non-Color and invert G before the Normal Map node. |

The primary agent uses the technical QA report and checks the final folder, opens the packed `.blend` in a separate Blender session, and verifies map connections, resolution, channels, color spaces, and glass appearance where applicable. Record the checked revision, measured values, and any findings. The primary agent coordinates fixes with the file owners and sends the model rendered with the exported maps to the visual review agent for the final review from section 4. If an important sidewall vanishes at an oblique angle, restore it to the mesh and update the export.

Include UE5 material settings for the recipient. ORM uses Masks with sRGB off. DirectX Normal uses Normalmap with sRGB and Flip Green Channel off. Opaque surfaces use Opaque. Keep the shared material if the asset includes glass. One setup for glass is Default Lit, Translucent, Surface ForwardShading, `Opacity = Lerp(0.13, 1, BaseColor.A)`, `Refraction = Lerp(1.49, 1.0, BaseColor.A)`. The Two Sided setting depends on the geometry. Report sorting, shadow, and Nanite limitations for this setup.

**Final automatic validation.** Run `asset_qa.py final` per the [procedure](../pipeline/validation.md#en) and link `Asset_QA.json` outside the game folder. Show status, triangle count and limit, TD range, overlap area on both UV sets and findings. Fix and retest FAIL. Keep REVIEW open. Where batch checks do not apply, report REVIEW with manual evidence and missing checks. Never fabricate a stage report. Visual review in section 4 remains mandatory after technical PASS. Separate `passed` from `waived` counts. For each exception give the location, measured TD, minimum and reason.

Deliver separate links to the five-file folder and the verified `.spp`, the actual triangle count, map resolution and settings, measured UV0 density, and the checks completed in Blender and Painter.
