# v7-validation · Asset QA

[Русский](#ru) · [English](#en) · [Пример / Example](asset.example.json)

<a id="ru"></a>
## Как провести проверку

Запускай из каталога ассета. В примере `kit/pipeline` указывает на папку скриптов распакованной v7. Укажи реальный путь. Для всех трёх команд используй Python 3.10+ с коннектором Painter. Если Blender отсутствует в PATH, передай `--blender "полный путь к blender.exe"` обеим командам `asset_qa.py`. Все каталоги отчётов должны быть новыми и находиться внутри рабочей папки. Не меняй проверенную версию файлов между этапами.

1. Скопируй `asset.example.json` в `asset.json`, замени примеры путями, именами и согласованными параметрами. Габариты и допуск задаются в метрах. Впиши назначение слоёв и рельефа. Если Height не предусмотрен, задай `"verify_relief": []`. Подготовь треугольный статический FBX с одним мешем и материалом, UV0 и UV1. Укажи целевое разрешение lightmap. При необходимости задай согласованные настройки ниже.
2. Запусти первую команду из [примера](#commands). Если статус отличается от PASS, следуй [правилам исправления](#repair-ru). При автоматическом исправлении используй путь `manifest` из ответа вместо `asset.json` во всех последующих командах. Перепроверь посадку рисунка. В игровую папку копируй FBX из прошедшей проверку карточки.
3. Запусти вторую команду только при PASS, свободном пути проекта и готовом Painter. Для `run` с новым мешем требуется `fresh_bake: true`. Сохрани тройку карт из `paint01/reopened` без повторного кодирования, переименуй по разделу 8. Подключи их напрямую в материале BLEND, упакуй и проверь цветовые пространства. Проверь настройки каналов и инверсию зелёного канала Normal в Blender визуально. В рабочую папку вынеси SPP. При другой открытой работе остановись до изменений.
4. Запусти третью команду. `qa-final/Asset_QA.json` хранит результаты отдельно от пяти игровых файлов. В ответе показывай `summary`, статус и существенные замечания. Подробности открывай по нужным островам, граням и слоям. Общий PASS относится к техническим проверкам. Остаётся независимая визуальная проверка по разделу 4.

<a id="commands"></a>
### Пример запуска / Commands

Run one command at a time. Continue only on PASS. Substitute your own paths, asset name and the returned manifest.

```text
python kit/pipeline/asset_qa.py mesh asset.json qa01 --repair
python kit/pipeline/painter_batch.py run asset.json paint01 --mesh-report qa01/mesh.json
python kit/pipeline/asset_qa.py final asset.json qa-final --mesh-report qa01/mesh.json --painter-report paint01/report.json --delivery outputs/Example_Asset
```

<a id="repair-ru"></a>
### Правила исправления

- Коды команд выше — 0 для PASS, 1 для FAIL, 2 для REVIEW. При сбое запуска, отсутствии отчёта или несогласованности версии приёмку останови. Низкоуровневый `mesh_qa.py` использует ненулевой код для обоих видов замечаний. Смотри поле `status`.
- При `--repair` скрипт пробует одну правку направления граней, нормалей углов и масштаба UV0 вокруг центра каждого острова, если выявлены только такие проблемы. Результат проходит полную проверку в новом процессе. Исходник остаётся на месте. При неудаче корректируй рабочую модель и собирай новую версию. Для текстурирования готового меша задай `preserve_source: true` и пропусти флаг исправления. При наличии SPP, внешней проекции, правок стыков или утверждённых исключений автоматическая правка пропускается.
- FAIL возвращается владельцу этапа. Ведущий исправляет геометрию, UV и экспорт, агент Painter исправляет материалы, запекание и карты. Технический агент разбирает REVIEW. После правки повтори проверку в новой папке. При повторе той же ошибки без прогресса остановись и зафиксируй причину. При изменении карточки пересоздай отчёт меша. После изменения сетки или UV пересоздай запекание в новой версии проекта.
- `apply` только добавляет слои и оставляет REVIEW. Для повторного `verify` используй `--bake-report` с предыдущим успешным отчётом этой же версии проекта. При изменении SPP вне проверенного процесса проверь происхождение запекания отдельно. Не переписывай хеши или статусы вручную. Если пакетная проверка невозможна, укажи REVIEW с причинами и измерениями. Это касается нескольких мешей, нестандартного раздельного экспорта и непроверенного режима Combine.

### Пороги и исключения

Общая TD по площади имеет допуск 0,10 px/см, у каждого острова UV0 допуск ±5%. По умолчанию отступ от края равен 4 px для UV0 и 2 px для UV1. Между островами требуется вдвое больше. Если ближайшая пара за пределами проверяемой зоны, в отчёте расстояние равно `null`. Анизотропия свыше 1,6 на площади более 1% даёт REVIEW. Это настраиваемые стартовые значения. Договаривайся о них до проверки. Наложения считаются в долях атласа, процентах и квадратных пикселях. Тройное перекрытие считается один раз.

<a id="views-ru"></a>
### Видимость и исключения UV0

Перенеси условия из существующего вопроса о подвижности и осмотре в `inspection`. Укажи ближайшую дистанцию `closest_m` в метрах и режим `interaction`. Для `static` используй одобренные `views`. В проверяемом FBX перед соответствует −Y, зад +Y, слева −X, справа +X, сверху +Z, снизу −Z. Названия направлений заданы в примере ниже. Если ориентация отличается, пересчитай направления. При переносе (`carry`), вращении (`rotate`) или осмотре в инвентаре (`inventory`) проверяются все шесть сторон и диагонали. Для сочетаний выбери самый свободный режим и укажи наличие подвижных частей через `moving_parts`. При неизвестной подвижности (`unknown`), неизвестной дистанции, стекле (`glass`), режиме `articulated` или движущихся частях скрытость требует REVIEW. Проверь все положения или восстанови обычную плотность. Подставь условия своего проекта вместо примеров.

Для стандартной TD исключения не нужны. Если утверждено снижение для скрытой поверхности, выполни следующие шаги.

1. На отдельной триангулированной копии для экспорта примени модификаторы, проверь метры, UV0 и ориентацию. В режиме объекта задай булев атрибут `hidden_lowres` на всех гранях нужного острова. Команда ниже помечает остров, содержащий грань 42 **исходника**. Вызови её из Blender Python после добавления папки `pipeline` в `sys.path`. Укажи свой объект и грань. Для снятия метки передай `enabled=False`.
2. Сохрани эту копию в отдельном рабочем BLEND и экспортируй тот же меш в FBX с одним материалом. Закрепи снимок в `uv_intent_source`, сохрани его неизменным на время проверки. На первом запуске без `approved_uv0` и без `--repair` возьми `fingerprint` из `uv.UV0.islands` и сверь `hidden_lowres`. Из-за сниженной плотности этот запуск может вернуть FAIL. Для исключения используй только согласованную причину и нижнюю границу в px/см. Повтори проверку в новом каталоге.
3. Сохраняй решения по отпечатку из пар координат вершин и UV0 каждого треугольника. Округление имеет шаг 0,01 мм и 0,000001 UV. Порядок треугольников и номера вершин не влияют на сопоставление. Изменение острова, включая его триангуляцию, может аннулировать только связанные с ним исключения. При неоднозначном совпадении автоматический допуск запрещён. Суммы всего FBX и исходного BLEND сохраняют привязку проверок к текущей поставке. После правок заново запусти проверку даже при прежних отпечатках.
4. Для намеренных повторов перечисли каждую пару полностью совмещённых UV0 с её причиной. У трёх совпадающих островов три пары. Согласование наложения не даёт разрешения снижать TD. UV1 остаётся уникальной. В старых тестовых карточках с `approved_uv0.sha256` сначала убери старый блок и проверь модель без исключений, затем сопоставь решения с реальными участками. Не переноси старые номера автоматически.

```python
from uv_intent import mark_hidden
keys = mark_hidden(bpy.data.objects["SM_Crate"], [42])
```

```json
{
  "inspection": {
    "interaction": "static", "closest_m": 1.5,
    "views": ["front", "back", "left", "right", "top"],
    "moving_parts": false, "glass": false
  },
  "uv_intent_source": {"blend": "work/marked.blend", "object": "SM_Crate"},
  "approved_uv0": {
    "waivers": [
      {"fingerprint": "<island fingerprint>", "reason": "Underside on floor", "min_px_cm": 2.5}
    ],
    "stacks": [
      {"fingerprints": ["<first fingerprint>", "<second fingerprint>"], "reason": "Matching trim"}
    ]
  }
}
```

Удали ненужные поля примера. Для обзора снизу добавь `bottom`. Для каждого проверяемого исключения скрипт посылает лучи из двух точек на каждое разрешённое направление и промежуточные диагонали к четырём точкам каждого треугольника. Используется текущее положение всех граней FBX. При первом попадании в целевую грань засчитывается её доля площади. Видимость хотя бы 10% площади с одного ракурса вызывает FAIL, отдельные попадания ниже порога вызывают REVIEW. Нулевое число попаданий само по себе не доказывает скрытость. Проверь также косые ракурсы, щели, возможные положения и прозрачность. Предметы окружения вне FBX не участвуют в проверке.

В `density_status` отдельно учитываются `passed`, `waived`, `review` и `failed`. Для `waived` указываются фактическая TD, минимум, причина и результат проверки видимости. Снижение ниже минимума или превышение верхнего допуска остаётся ошибкой. Вся модель сохраняет измеренную плотность, допуск 0,10 px/см проверяется по обычным островам. Выводи счётчики `summary.density_counts` даже при итоговом PASS.

### Запекание и изменённые стыки

При обычном low-as-high поле `projection` не нужно. Следующие фрагменты добавляются в карточку только для соответствующих режимов.

```json
{"projection":{"high":"source/high.fbx","cage":"source/cage.fbx","rear_m":0.001,"samples":4}}
```

Для пользовательской оболочки нужен тот же порядок вершин и треугольников, что в игровом FBX. Проверяются пересечения с high и low, самопересечения несмежных граней, направление отступа и попадания 1 или 4 лучей на треугольник. При нескольких объектах в high задай `targets` внутри `projection`, например `{"0":"Door","1":"Frame"}` для соответствующих индексов граней low. Без сопоставления всех граней нужен REVIEW. Если нет файла Cage, укажи `front_m` вместо `cage`. Приближённая проверка вдоль нормали грани требует отдельной сверки дистанций в Painter. Выборка лучей не исключает локальные дефекты между точками. Проверь результат на рендере.

```json
{"changed_joints":true,"joint_check":{"aligned":true,"mask":"before/joints.png","Normal_DX":"before/normal.png","ORM":"before/orm.png","delta":0.1}}
```

Для стыков нужны исходные карты, совмещённые с конечной UV0, и маска того же разрешения. Сравниваются RGB Normal и красный канал AO из ORM внутри белой области. Превышение порога, пустая информация о сравнении или необычные векторы Normal требуют разбора. Координаты пикселей отсчитываются слева снизу. При изменении развёртки перепроецируй исходные карты до проверки. Сравни также рендеры при одинаковом освещении, особенно при изменениях рисунка или собственной тени.

<a id="en"></a>
## Running validation

Work from the asset directory. Replace `kit/pipeline` in the [commands](#commands) with the scripts directory. Use Python 3.10+ with the bundled connector. Supply `--blender "path to blender.exe"` to both controller commands if needed. Each output directory must be new and inside the workspace.

1. Copy `asset.example.json` to `asset.json`. Fill in the agreed values, dimensions and tolerance in metres, lightmap resolution, paths, editable layers and relief names. Set `"verify_relief": []` if no relief is intended. Export one triangulated static mesh with one material and UV0/UV1.
2. Run the first command. `--repair` permits one attempt on a generated copy to correct winding, corner normals or UV0 island scale. Blender retests the candidate in a fresh process. Use the returned `manifest` in subsequent commands and its FBX for delivery. Check artwork alignment. For supplied meshes set `preserve_source: true` and omit repair. Existing SPPs, external projection, joint edits and UV exceptions suppress automatic changes.
3. Only after PASS, run the second command using a new SPP path and `fresh_bake: true`. Leave unrelated Painter projects alone. Copy the three reopened PNGs unchanged, renaming them per section 8. Pack these files into the BLEND, linked directly to an active material output. Check channel routing, color spaces and green inversion in Blender. Keep the SPP separate.
4. Run the last command. Link `qa-final/Asset_QA.json` outside the five game files. Show the summary, findings and status. A technical PASS still requires the independent visual review.

### Handling results

The controller and Painter use PASS (0), FAIL (1) and REVIEW (2). The raw Blender script exits nonzero for either unresolved state. Read the status. Missing reports, process errors and revision mismatches block acceptance. On failure the lead fixes geometry or UVs, the Painter agent fixes maps and materials. Technical QA inspects REVIEW. Rerun affected stages in new folders. Stop repeating an unchanged failure. Recheck a changed manifest and rebake any changed mesh or UV layout.

`apply` leaves REVIEW until `verify`. Pass `--bake-report` with a previous successful report from this same saved revision for follow-up operations. For outside edits verify bake provenance separately. Never change a recorded verdict or checksum manually. Report REVIEW with actual measurements when multiple meshes, separate export passes, unavailable Combine settings or other special cases prevent automatic checks.

### Limits and optional fields

The starting limits are 0.10 px/cm overall and ±5% per UV0 island. Borders are 4 px on UV0 and 2 px on UV1. Island spacing is twice the border. A null gap means no eligible pair within search range. Anisotropy over 1.6 across more than 1% of surface area flags REVIEW. Agree on changes before validation. Overlap is the union of multiply covered regions, reported as atlas fraction, percent and pixels squared.

<a id="views-en"></a>
### Visibility and UV0 waivers

Use the [Python and JSON examples above](#views-ru) and omit unused fields.

- Record the existing mobility answer as `inspection`. Use the nearest distance in metres, `closest_m`. For `static`, specify accessible `views` in the exported frame. Front is −Y, back +Y, left −X, right +X, top +Z and bottom −Z. Add `bottom` if accessible. Carry, rotation and inventory inspection (`carry`, `rotate`, `inventory`) force all sides. Choose the most permissive mode and record moving parts separately. Unknown interaction or missing distance, `glass`, `articulated` and `moving_parts` require REVIEW for otherwise hidden claims. Check all poses or restore regular density.
- On an applied, triangulated single-user export copy in Blender Object Mode, set the boolean FACE attribute `hidden_lowres` on complete islands. Add the kit's pipeline folder to `sys.path`, then call `uv_intent.mark_hidden(obj, [42])` with an actual source face index. Pass `enabled=False` to clear. Save a separate marked BLEND under `uv_intent_source` and export the same mesh with one material. First run without approvals or repair. Read `uv.UV0.islands` even on TD failure. Confirm the marker and use the exported fingerprint, agreed reason and minimum for each waiver. Never use triangle IDs as persistent approvals.
- Fingerprints group paired world positions and UV0 corners by triangle, rounded to 0.01 mm and 0.000001 UV. Vertex and triangle reordering is safe. Edited or ambiguous islands cannot reuse their exceptions. Recheck the complete FBX every time. The full file and marked snapshot hashes still bind stage reports. Revisit old file-based approvals once using a fresh run without the legacy block. Never approve new fingerprints automatically.
- Every check casts rays against the current FBX from two distances along accessible axes and diagonals towards four points per triangle. At least 10% of the island's area visible from any view triggers FAIL. Smaller nonzero coverage triggers REVIEW. Zero sampled hits cannot establish invisibility alone. Inspect gaps and grazing views. External scene geometry is outside this test.
- Report `density_status` and `summary.density_counts` separately for passed, waived, review and failed. Waived rows include measured density, minimum, reason and ray evidence. A waiver cannot excuse excess density or falling below the minimum. The overall metric is retained. The global tolerance is applied to regular islands. For intentional stacks supply each fully overlapping pair of UV0 fingerprints with a reason. This grants no density waiver. UV1 remains unique.
- Omit `projection` for low-as-high. A custom cage must preserve vertex and triangle order. Checks include intersections with high and low, non-adjacent self-intersections, outward offsets and 1 or 4 rays per triangle. For multi-object high FBX files map every low triangle to its intended object in `projection.targets`, for example `{"0":"Door","1":"Frame"}`. Without a cage file use `front_m` instead of `cage`. Face-normal distance simulation needs manual review of Painter settings. Sampling cannot verify every baked pixel.
- For modified joints, specify `changed_joints` and `joint_check`. Reproject original maps onto the final UV layout first. Supply an aligned white-on-black region mask at export resolution. Compare Normal RGB and AO in ORM red. Inspect changes above delta, missing baselines and suspect normals. Pixel positions start at bottom left. Compare matched renders as well.
