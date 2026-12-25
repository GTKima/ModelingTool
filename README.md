# ModelingTool · GodTierStudio

**[Download v6-public.zip](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/v6-public.zip)** · [Русский](README.ru.md) · [All 13 examples](examples/README.md) · [Results CSV](examples/metrics.csv) · [Setup and troubleshooting](docs/setup.md)

Turn a reference into a static game prop with Codex, Blender and Substance 3D Painter. Review the drawings, choose a triangle budget and approve which details should be geometry, normal-map relief or color. The kit includes the agent instructions, mesh checks, a Painter batch runner and a patched Painter MCP connector.

| Reference | Render | FBX wireframe |
|:---:|:---:|:---:|
| [![Mantel clock · Reference](examples/DEC_003/reference.png)](examples/DEC_003/reference.png) | [![Mantel clock · Render](examples/DEC_003/render.png)](examples/DEC_003/render.png) | [![Mantel clock · Wireframe](examples/DEC_003/wireframe.png)](examples/DEC_003/wireframe.png) |
| [![Canapé · Reference](examples/US-FUR-004/reference.png)](examples/US-FUR-004/reference.png) | [![Canapé · Render](examples/US-FUR-004/render.png)](examples/US-FUR-004/render.png) | [![Canapé · Wireframe](examples/US-FUR-004/wireframe.png)](examples/US-FUR-004/wireframe.png) |
| [![Display cabinet · Reference](examples/US-FUR-003/reference.png)](examples/US-FUR-003/reference.png) | [![Display cabinet · Render](examples/US-FUR-003/render.png)](examples/US-FUR-003/render.png) | [![Display cabinet · Wireframe](examples/US-FUR-003/wireframe.png)](examples/US-FUR-003/wireframe.png) |

The clock, canapé and cabinet are examples from earlier production runs. Open any image for the original resolution. The wireframes show the actual exported triangles.

## Try it with one reference

1. [Download `v6-public.zip`](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/v6-public.zip). From a repository checkout, run `python scripts/package.py` to build it in `dist/`. You can also work from the checkout directly.
2. In a fresh Codex chat with access to a local workspace, attach the kit and your reference. The tested environment for these assets was Windows, Blender **5.2.4 LTS** and Substance 3D Painter **12.1.3**. See [requirements](docs/setup.md) for dependencies and permissions.
3. Send this prompt.

> Follow en/AGENTS.md in the kit for the attached reference.

Use one chat per asset. Review the assumptions, dimensions and numbered preview before approving modeling. The workflow checks the original reference again at blockout and final review. The agent uses the bundled Painter connector. UI control requires separate, explicit permission.

**Delivery** · A packed Blender project, static FBX and three PNG maps (BaseColor, ORM, DirectX Normal). The editable Painter project stays in a separate working folder. UE5 import and in-engine validation are outside this workflow.

**[Share your test results](https://github.com/GTKima/ModelingTool/issues/new?template=feedback-en.yml)** · Tell us how far you got, even if setup failed. Reports are public.

## What production looked like

The 13 approved examples span **3,384–29,704 triangles**. The median recorded chat time was **61.8 minutes** including preparation and separate revisions. These are historical v4-opt and v5-bugfix projects. Some use project-specific smart materials. The v6-public kit adds closer visual checks. Its full production time has yet to be measured.

[Download the interactive gallery](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/ModelingTool-gallery.zip) · [Method and limitations](docs/method.md) · [Changes](CHANGELOG.md)

Extract the gallery ZIP, then open `examples/gallery.html` locally in a browser. The gallery contains only reference pictures, renders, wireframes and measurements.

## Source

[Agent workflow](en/AGENTS.md) · [Pipeline](pipeline/README.md) · [Painter MCP source](SubstancePainterMCP/README.md) · [Credits and rights](NOTICE.md)

## License and attribution

© 2026 **GodTierStudio** · [Full scope](LICENSE) · [Attribution](NOTICE.md)

The original code is [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). Instructions and documentation are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The [Painter connector](SubstancePainterMCP/LICENSE) retains its MIT license and elliezu credit. The example images and studio branding are excluded. No in-game credit is required solely for using ModelingTool.
