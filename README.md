# ModelingTool · GodTierStudio

**v7.1 · [Download kit](https://github.com/GTKima/ModelingTool/releases/download/v7.1/v7.1.zip)** · [Русский](README.ru.md) · [All 13 examples](examples/README.md) · [Results CSV](examples/metrics.csv) · [Setup and troubleshooting](docs/setup.md)

Turn a reference into a static game prop with Codex, Blender and Substance 3D Painter. Review the drawings, choose a triangle budget and approve which details should be geometry, normal-map relief or color. The kit includes the agent instructions, mesh checks, a Painter batch runner and a patched Painter MCP connector.

| Reference | Render | FBX wireframe |
|:---:|:---:|:---:|
| [![Mantel clock · Reference](examples/DEC_003/reference.png)](examples/DEC_003/reference.png) | [![Mantel clock · Render](examples/DEC_003/render.png)](examples/DEC_003/render.png) | [![Mantel clock · Wireframe](examples/DEC_003/wireframe.png)](examples/DEC_003/wireframe.png) |
| [![Canapé · Reference](examples/US-FUR-004/reference.png)](examples/US-FUR-004/reference.png) | [![Canapé · Render](examples/US-FUR-004/render.png)](examples/US-FUR-004/render.png) | [![Canapé · Wireframe](examples/US-FUR-004/wireframe.png)](examples/US-FUR-004/wireframe.png) |
| [![Display cabinet · Reference](examples/US-FUR-003/reference.png)](examples/US-FUR-003/reference.png) | [![Display cabinet · Render](examples/US-FUR-003/render.png)](examples/US-FUR-003/render.png) | [![Display cabinet · Wireframe](examples/US-FUR-003/wireframe.png)](examples/US-FUR-003/wireframe.png) |

The clock, canapé and cabinet are examples from earlier production runs. Open any image for the original resolution. The wireframes show the actual exported triangles.

## Automatic validation

Before baking, Blender reimports the exported FBX. It checks the triangle budget, topology, normals, UV overlap and spacing, and texel density on each UV0 island. For example, a 5.12 px/cm island can trigger a finding even if the overall density is exactly 10.24 px/cm. With an external high-poly source, the tool can check cage intersections and sample projection rays.

Each approved low-density island has a reason and minimum in px/cm. Approvals follow the island across unrelated edits. Removing a cover can expose an unchanged island, so Blender samples visibility again on every check. The report distinguishes `passed` from `waived`. [Marking a hidden region in Blender](pipeline/validation.md#views-en).

An optional repair pass corrects normal orientation and island scale on a copy of a generated mesh. Blender checks the new FBX again. At delivery the tool matches Blender and Painter reports, opens the packed BLEND and checks the five game files. A separate **`Asset_QA.json`** records the measurements and verdict.

| Status | What happens next |
|---|---|
| PASS | Proceed to visual inspection |
| REVIEW | Inspect the flagged area or confirm missing evidence |
| FAIL | Fix the cause and rerun the checks |

[Commands, thresholds and limits](pipeline/validation.md#en) · One static mesh and one Texture Set.

## Painter changes

Version 7.1 preserves the requested stack order and measures the effect of masked wear and individual relief layers. Approved repeats use a temporary bake FBX. The runner restores the game mesh and compares exports from the saved SPP byte for byte. It verifies and backs up the previous workspace project before switching revisions. [Checks and revision changes](pipeline/README.md#revision-en).

## Try it with one reference

1. [Download the v7.1 kit](https://github.com/GTKima/ModelingTool/releases/download/v7.1/v7.1.zip) or run `python scripts/package.py` from this checkout to build it in `dist/`.
2. In a fresh Codex chat with access to a local workspace, attach the kit and your reference. The tested environment for these assets was Windows, Blender **5.2.4 LTS** and Substance 3D Painter **12.1.3**. See [requirements](docs/setup.md) for dependencies and permissions.
3. Send this prompt.

> Follow en/AGENTS.md in the kit for the attached reference.

Use one chat per asset. Review the assumptions, dimensions and numbered preview before approving modeling. The workflow checks the original reference again at blockout and final review. The agent uses the bundled Painter connector. UI control requires separate, explicit permission.

**Delivery** · A packed Blender project, static FBX and three PNG maps (BaseColor, ORM, DirectX Normal). The editable Painter project stays in a separate working folder. UE5 import and in-engine validation are outside this workflow.

**[Share your test results](https://github.com/GTKima/ModelingTool/issues/new?template=feedback-en.yml)** · Tell us how far you got, even if setup failed. Reports are public.

## What production looked like

The 13 approved examples span **3,384–29,704 triangles**. The median recorded chat time was **61.8 minutes** including preparation and separate revisions. These are historical v4-opt and v5-bugfix projects. Some use project-specific smart materials. No comparable multi-asset benchmark is available for v7.1 yet.

[Download the interactive gallery](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/ModelingTool-gallery.zip) · [Method and limitations](docs/method.md) · [Changes](CHANGELOG.md)

Extract the gallery ZIP, then open `examples/gallery.html` locally in a browser. The gallery contains only reference pictures, renders, wireframes and measurements.

## Source

[Agent workflow](en/AGENTS.md) · [Pipeline](pipeline/README.md) · [Painter MCP source](SubstancePainterMCP/README.md) · [Credits and rights](NOTICE.md)

## License and attribution

© 2026 **GodTierStudio** · [Full scope](LICENSE) · [Attribution](NOTICE.md)

The original code is [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). Instructions and documentation are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The [Painter connector](SubstancePainterMCP/LICENSE) retains its MIT license and elliezu credit. The example images and studio branding are excluded. No in-game credit is required solely for using ModelingTool.
