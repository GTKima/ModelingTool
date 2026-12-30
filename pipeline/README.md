# v7.1

© 2026 GodTierStudio · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [NOTICE](../NOTICE.md)

## Русский

**Сначала выполни [автопроверку v7](validation.md#ru).** До Painter нужен `mesh.json` со статусом PASS. После экспорта запусти `asset_qa.py final`.

Выбери [русскую инструкцию](../ru/AGENTS.md). Сохрани проекты и исходники ассета в отдельной рабочей папке. Для каждой передачи между агентами используй короткую карточку с утверждёнными параметрами, путями к исходникам, текущей версией и незавершёнными проверками. Передавай проверяющему референс и нужный набор ракурсов.

### Painter

Все агенты работают в фоне. Для любого управления интерфейсом Painter ведущий сначала получает явное разрешение пользователя на конкретное действие. При сбое действуй по разделу 7. Используй сборку с `features.inspect_paint_context = true`. Сценарий проверяет именованный стек и записывает в `paint_context` путь, назначенную Normal и режим смешивания. При `review_required` проверка Combine остаётся открытой, даже если экспорт успешен.

Запусти Painter с поддержкой Remote Scripting и установи коннектор из комплекта по разделу 1. Запускай сценарий тем же Python, в который установлен `substance-painter-mcp`. Для нового статического ассета с одним Texture Set, атласом 0–1 и запеканием low-as-high подготовь FBX и изображения каналов. Скопируй `asset.example.json` в папку ассета, подставь точные имена и пути. Указывай слои снизу вверх. Пути меша, проекта и текстур относительны к папке карточки. Группы с несколькими каналами получают отдельные Fill-слои с общей маской.

```text
python painter_batch.py run <карточка.json> <новая_папка_отчёта> --mesh-report <mesh.json>
python painter_batch.py apply <карточка.json> <новая_папка_отчёта> --mesh-report <mesh.json> --bake-report <previous-report.json>
python painter_batch.py verify <карточка.json> <новая_папка_отчёта> --mesh-report <mesh.json> --bake-report <previous-report.json>
```

После изменения топологии или UV0 выполни проверки разделов 4–7. Для `run` укажи `"fresh_bake": true`, новую версию FBX и свободный путь к `.spp`. Сценарий остановится до обращения к Painter, если проект уже существует. Для нового проекта он запустит запекание даже при назначенных Normal и AO. Без флага или при `false` можно продолжить прежний проект с неизменённым мешем. В отчёте `bake_performed` показывает, выполнялось ли запекание. `apply` и `verify` работают с готовым проектом без нового запекания.

`run` создаёт или продолжает рабочий проект, запекает карты, добавляет слои и проверяет экспорт. `apply` добавляет согласованные слои в существующий рабочий `.spp`. `verify` сравнивает экспорт с указанными слоями Height вкл./выкл. и после открытия проекта. Для повторной проверки готовых слоёв используй `verify`. Сохраняй `report.json` и карты для рендера рядом с рабочим проектом. При ошибке сценарий возвращает этап и сообщение. Проверь их перед повторным запуском. Для проекта со сложным запеканием или несколькими Texture Set применяй соответствующие операции Painter по инструкции.

<a id="revision-ru"></a>
#### Проверки и смена ревизии

- Пересоздай отчёт меша для v7.1. При согласованных повторах UV0 Blender оставляет один остров в каждой группе, сдвигает остальные на +1 по U в отдельном `*.bake.fbx` рядом с отчётом и проверяет содержимое FBX. Сохрани этот файл на месте. При запекании скрипт временно загружает его, возвращает игровой FBX и проверяет назначения шести карт. При сбое перезагрузки проверь активный проект и меш до следующего действия.
- Укажи слои снизу вверх один раз. Скрипт сам переводит порядок для MCP. Сохраняй всю папку Painter до завершения `final`. Три экспорта из сохранённого SPP (`diagnostic`, `on`, `reopened`) должны совпасть побайтово. В игровую папку идут только карты из `reopened`. Сравнения в `isolated_*` показывают вклад маскированных слоёв и рельефа. Итоговый отчёт содержит `stages.delivery.layer_effects`. Изменения Normal только на один уровень из 255 требуют ручной проверки.
- Для перехода к новой ревизии того же ассета в той же папке укажи новый путь SPP и `fresh_bake: true`. Получи новый `mesh.json`. Только если предыдущая рабочая копия открыта и её смена согласована, добавь к `run` оба аргумента ниже. Пути отсчитываются от текущего каталога. Чужой проект оставь открытым.

```text
--replace-workspace-copy Asset_v01.spp --previous-report paint01/report.json
```

Скрипт сверяет путь, ассет, Texture Set, прошлый PASS и SHA-256. Предыдущий проект сохраняется в `previous_project_backup.spp`. Если есть несохранённые изменения, сначала создаётся `unsaved_session.spp` и сверяется экспорт с прошлой версией. При расхождении переход блокируется. Сохрани обе версии и разберись в причине. Для проверки текущей ревизии по-прежнему нужен `--bake-report`.

### Экспорт при нехватке видеопамяти

1. Сохрани рабочую копию и проверь свободную видеопамять. Отложи тяжёлые задачи Blender. При сбросе драйвера останови очередь, проверь связь и состояние проекта. Не закрывай несохранённый проект и не повторяй сбойный запуск автоматически.
2. Используй отдельную копию `.spp` с предпросмотром 512–1024. Уменьшай только разрешение просмотра. Сохрани исходники, разрешение запекания и размер игровых карт. После изменения геометрии на новой версии FBX заново запеки карты меша.
3. В этом режиме агент Painter управляет отдельными проходами через API. Обычный `painter_batch.py run` экспортирует карты вместе. Подготовь три пресета для BaseColor, ORM и Normal DirectX с теми же источниками, упаковкой каналов и полями. Сравни раздельный и общий экспорт на малом размере. Затем выполни по одному проходу в целевом разрешении, дожидаясь завершения предыдущего. При временном отключении слоёв сохрани зависимости и восстанови состояние после каждого прохода даже при ошибке. Сверь привязки перед сохранением.
4. Повтори проверку рельефа вкл./выкл. и экспорта после открытия `.spp`. Проверь размеры и контрольные суммы. При расхождении укажи количество изменившихся пикселей и максимальную разницу. Отметь несовпадение как открытый вопрос до приёмки.

### Blender

Для диагностики отдельно от основного запуска можно выполнить проверку процессом Blender на экспортированном FBX. Для статического FBX с одним мешем передай карточку с `overall.dims` в метрах, `overall.tol` в метрах, `triangle_budget`, `texture_resolution` и `texel_density_px_cm`. При заданном pivot передай `pivot_m`. Проверь пункты `findings` и отчёт по UV до приёмки. Намеренно совмещённые повторы UV0 и более сложные FBX разбирай отдельно по инструкции.

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python mesh_qa.py -- <меш.fbx> <отчёт.json> <спецификация.json>
```

## English

**Run [v7 validation](validation.md#en) first.** Painter requires a current PASS in `mesh.json`. After export run `asset_qa.py final`.

Use the [English instructions](../en/AGENTS.md). Keep asset projects and sources in a dedicated workspace. Hand each agent a compact brief containing the approved settings, input paths, current revision, and outstanding checks. Supply the reference and the relevant views to visual review.

### Painter

All agents work in the background. The primary agent must obtain explicit user approval for each Painter UI action in advance. Follow section 7 on failures. Use the build with `features.inspect_paint_context = true`. The runner checks the named stack and records the path, assigned normal and mixing mode in `paint_context`. A `review_required` flag leaves the Combine check pending even if export succeeded.

Start Painter with Remote Scripting enabled and install the bundled connector from section 1. Run this script with the same Python environment that contains `substance-painter-mcp`. For a new static asset with one Texture Set, a regular 0–1 atlas, and a low-as-high bake, prepare the FBX and source images. Copy `asset.example.json` into the asset workspace and set its exact names and paths. List the layers from bottom to top. Mesh, project, and image paths are relative to the manifest. A group with multiple channels gets a separate Fill layer per channel and a shared mask.

```text
python painter_batch.py run <manifest.json> <new_report_folder> --mesh-report <mesh.json>
python painter_batch.py apply <manifest.json> <new_report_folder> --mesh-report <mesh.json> --bake-report <previous-report.json>
python painter_batch.py verify <manifest.json> <new_report_folder> --mesh-report <mesh.json> --bake-report <previous-report.json>
```

After changing topology or UV0, follow sections 4–7. For `run` set `"fresh_bake": true`, a new FBX revision and an unused `.spp` path. The runner stops before contacting Painter if that project exists. For a new project it starts baking even if Normal and AO are already assigned. With the flag omitted or `false`, resume an existing project only for an unchanged mesh. The `bake_performed` field reports whether the runner baked maps. `apply` and `verify` work on prepared projects without rebaking.

`run` creates or resumes the working project, bakes maps, adds layers, and verifies the export. `apply` adds approved layers to an existing working `.spp`. `verify` compares exports with the selected Height layers on and off, then repeats the export after reopen. Use `verify` to recheck layers already present in the project. Keep `report.json` and the maps for rendering beside the project. If an operation fails, inspect the reported step and error before retrying. For complex bakes or multiple Texture Sets, use the relevant Painter operations in the instructions.

<a id="revision-en"></a>
#### Checks and revision changes

- Regenerate the mesh report for v7.1. For approved UV0 stacks Blender keeps one representative per group, shifts duplicates by +1 U in a separate `*.bake.fbx` next to the report and checks its mesh payload. Keep it there. The runner temporarily loads the bake mesh, restores the game FBX and checks six map assignments. If reload fails, inspect the project and mesh before proceeding.
- List layers bottom to top once. The runner handles MCP ordering. Keep the entire Painter output directory through `final`. Three exports from saved SPP loads (`diagnostic`, `on`, `reopened`) must match byte for byte. Deliver the `reopened` maps. The `isolated_*` passes measure masked and relief layers. Read `stages.delivery.layer_effects` for pixel counts. Normal differences of only one level out of 255 require review.
- For a new revision of the same asset in the same folder, use a new SPP path and `fresh_bake: true`. Regenerate `mesh.json`. Only when the previous workspace copy is open and approved for replacement, append both options below to `run`. The paths are relative to the current directory. Leave unrelated projects open.

```text
--replace-workspace-copy Asset_v01.spp --previous-report paint01/report.json
```

The runner checks path, asset, Texture Set, previous PASS and SHA-256. The previous project is backed up as `previous_project_backup.spp`. For unsaved changes it first makes `unsaved_session.spp` and compares current exports with the previous revision. A mismatch blocks the transition. Preserve both versions and investigate. Same-revision verification still uses `--bake-report`.

### Export with limited GPU memory

1. Save a working copy and check free GPU memory. Pause heavy Blender work. After a driver reset, stop the queue and check connection and project state. Never close unsaved work or automatically repeat the failed operation.
2. Use a separate `.spp` copy with a 512–1024 preview. Lower only the preview resolution. Preserve full source, bake and delivery sizes. After geometry changes, rebake on the new FBX revision.
3. In this mode the Painter agent runs individual passes through the API. Standard `painter_batch.py run` exports the maps together. Prepare individual presets for BaseColor, ORM and Normal DirectX with matching sources, channel packing and padding. Compare separate and combined exports at a small size. Then run one pass at a time at the target resolution, waiting for each to finish. If temporarily disabling layers, preserve dependencies and restore state after every pass, including on error. Check bindings before saving.
4. Repeat relief on/off and export checks after reopening the `.spp`. Check sizes and hashes. On mismatch, report changed pixel counts and maximum deltas. Keep the discrepancy open for review.

### Blender

For diagnostics outside the main runner, run QA in a separate Blender process on the exported FBX. For a static FBX with one mesh, pass a brief with `overall.dims` in meters, `overall.tol` in meters, `triangle_budget`, `texture_resolution`, and `texel_density_px_cm`. Include `pivot_m` when the pivot is specified. Review `findings` and the UV report before accepting the export. Review intentionally stacked UV0 repeats and more complex FBX files separately under the instructions.

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python mesh_qa.py -- <mesh.fbx> <report.json> <spec.json>
```
