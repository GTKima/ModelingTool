# Installation and troubleshooting

[Home](../README.md) · [Русский](#ru)

## Windows setup

The production examples used Blender 5.2.4 LTS and Adobe Substance 3D Painter 12.1.3 on Windows. These are the recorded versions for this setup. Compatibility with other releases needs separate verification.

1. Use a local agent client such as Codex with access to the project folder, images, Python and background commands. Install Blender and a licensed copy of Painter. The Painter connector specifies Python 3.10 or newer. The package does not redistribute the applications or the studio's smart materials.
2. Use a fresh chat and workspace for each asset. Supply one or more original images, any known dimensions and any materials you want to use. Keep originals separate. For existing models, specify whether the task is texture-only.
3. Point the agent at [the English instructions](../en/AGENTS.md). Review section 1 first. It describes the Blender bridge, the external [blender-modeler skill](https://github.com/calebrisc/blender-modeler), dependencies and permissions. Check install prompts before accepting. Use the included `SubstancePainterMCP.zip` for Painter. The connector still carries the v5-bugfix label because this kit reuses its exact build.
4. Have the agent verify the Blender response and Painter connection. Set permitted roots to the asset's own folders. Confirm the intended project is active before work begins. Painter operates in the background. Starting it does not grant mouse or keyboard control.

## Diagnostics

| Symptom | Check |
|---|---|
| Installed but disconnected | Verify server registration, executable path and the live connection independently. After a folder move, check the interpreter path in the client. |
| Painter reports no active stack | Confirm the correct open project and named Texture Set, and check `features.inspect_paint_context`. See [pipeline notes](../pipeline/README.md#painter-1). |
| UVs or topology changed | Use a new FBX revision and a fresh SPP path. Set `fresh_bake` to true on the initial run. |
| GPU reset during 4K output | Keep the saved revision, validate each map and follow [limited-memory export](../pipeline/README.md#export-with-limited-gpu-memory). Separate passes require agent coordination. |
| Painter is unavailable | Drafting and mesh work can proceed. Identify the missing SPP and any unverified material steps in the report. |

## Maintainer checks

Run from the repository root in a dedicated environment. Tests use local fixtures and do not run a production bake.

```powershell
python -m pip install -e "./SubstancePainterMCP[dev]"
python -m pytest tests SubstancePainterMCP/tests
python scripts/package.py
python tests/check_kit.py work/test-new --blender blender
```

The ZIP test exercises a fresh Blender process, mesh corrections and final acceptance with simulated Painter evidence. Choose a new report directory each time.

The portable ZIP contains both instructions, the validation and Painter scripts, the license and attribution files, and the patched connector archive. Keep the entire extracted directory together.

<a id="ru"></a>
## Настройка в Windows

[Как провести автопроверку](../pipeline/validation.md#ru). Для регрессионного теста из исходников используй команды выше с новым каталогом результатов.

Примеры делали на Windows с Blender 5.2.4 LTS и Adobe Substance 3D Painter 12.1.3. Другие версии требуют отдельной проверки. Для коннектора нужен Python 3.10 или новее. Blender, Painter и библиотека материалов студии в поставку не входят.

1. В локальном клиенте Codex открой отдельный чат для модели и рабочую папку. Приложи архив, исходные ракурсы и известные размеры. Для готового меша укажи, если нужно только текстурирование.
2. Выбери [русскую инструкцию](../ru/AGENTS.md). Изучи раздел 1 о компонентах Blender, навыке blender-modeler и подключении Painter. Проверь запрашиваемые разрешения. Используй `SubstancePainterMCP.zip` из комплекта. Внутри сохранена маркировка v5-bugfix, поскольку сборка коннектора не менялась.
3. Агент проверяет ответы программ и нужный проект. Разрешённые пути коннектора ограничь папками ассета. На управление интерфейсом нужно отдельное согласие.
4. При сбое подключения сверь регистрацию сервера, путь интерпретатора и открытый проект. При ошибке активного стека проверь Texture Set и `features.inspect_paint_context`. После изменения UV или сетки задай новый FBX, новый путь SPP и `fresh_bake` при первом запуске. При нехватке видеопамяти см. [раздельный экспорт](../pipeline/README.md#экспорт-при-нехватке-видеопамяти).
5. Если Painter недоступен, можно подготовить схему и сетку. Отметь отсутствие SPP и все пропущенные проверки в отчёте.
