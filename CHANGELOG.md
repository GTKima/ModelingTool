# Changes

## v7.1 · 2026-12-30 · Painter and delivery checks / Painter и проверка поставки

- Fixed the bottom-to-top manifest order. Check the saved stack, masked material channels and each relief layer against isolated exports.
- Compare exact PNG hashes from saved SPP loads. For approved UV0 repeats, generate a checked bake-only FBX, restore the game mesh and verify assigned mesh maps.
- Require an explicit workspace path and prior PASS report for revision changes. Back up the previous project and check unsaved session exports before switching.
- Исправлен порядок слоёв. После открытия SPP проверяются привязки и влияние отдельных слоёв на каналы карт.
- Для согласованных повторов UV0 создаётся временный FBX. После запекания проверяются возврат игрового меша, назначения карт и совпадение экспорта из сохранённого SPP.
- Для смены ревизии нужны явный путь и прошлый отчёт PASS. Перед переходом сохраняется резервная копия. Для несохранённой сессии дополнительно сверяются три карты.

## v7-validation · Local baseline / исходная тестовая сборка

- Added per-island fingerprints, Blender face markers, minimum density, viewing constraints, repeatable visibility checks and separate waiver counts. The existing viewing question covers pickup and inventory inspection.
- Уточнён вопрос об осмотре. Добавлены отпечатки островов, пометки граней в Blender, минимальная плотность, проверка видимости по доступным ракурсам и отдельный учёт исключений.

- Added pre-bake QA per island, overlap area, topology, shading normals, projection sampling, an optional correction pass and a five-file delivery report. The bundled Painter connector is unchanged.
- Добавлены проверка каждого острова, площади наложений, топологии, нормалей и проекции до запекания, исправление на копии и общий отчёт по пяти файлам. Коннектор Painter сохранён.

## 1.0.0 · v6-public

- Added a bilingual gallery viewer and explicit license notices to the source and the portable ZIP.
- Added full-resolution reference checks, matched crops of user priorities and a second review with final maps. Visible compromises go back to the owner.
- Added English and Russian setup notes, a portable ZIP builder, 13 historical examples and their measurement method.
- Retained the v5-bugfix pipeline behavior and the original bundled Painter MCP archive. The examples predate this revision.

## v5-bugfix

- Added a fresh-bake option for new Painter project revisions and instructions for constrained GPU memory.

## v4-opt

- Introduced compact handoffs, reusable mesh checks and Painter batch operations. Later revisions added background controls and checks for safely removing hidden contact faces.

## Русский

В v6-public добавлена повторная сверка приоритетных деталей с оригиналами до развёртки и после экспорта. Подготовлены двуязычная галерея, документация и переносимый архив со сведениями об авторах и лицензиях. Логика скриптов и архив MCP сохранены из v5-bugfix.
