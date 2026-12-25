# How the figures were measured

[English overview](../README.md) · [Русский](#ru) · [CSV](../examples/metrics.csv)

These are 13 completed, approved projects produced on Windows with the v4-opt and v5-bugfix workflows. The cabinet was revised in v5 after its v4 build. Each row refers to the final exported revision. Results include individual art direction, custom materials, revisions and occasional application recovery. Quality and time vary by reference and hardware.

- **Mesh.** Each final FBX was reimported into Blender 5.2.4 LTS. We counted loop triangles, UV layers and material slots. All 13 have two UV layers and one material slot. Each mesh was rendered again as a wireframe. Reference and beauty views can use different focal lengths and crops.
- **Textures.** All three maps were read from the export. Density is map width in pixels multiplied by the square root of the ratio of summed absolute UV0 triangle area to summed 3D triangle area in cm². Shared UV triangles count once per surface. A model-wide value can hide lower detail underneath. The méridienne and first salon armchair use lower density in parts of the atlas.
- **Time.** Values are minutes and seconds. For five split runs, preparation and production are distinct chat turns. Eight continuous runs are split approximately at the final markup approval using the response event time. Preparation includes drawings, the questionnaire and markup. Production includes modeling, UV work, Painter, export and checks. Later production turns for the cabinet, canapé and méridienne count as separate revisions. Edits during the first production turn stay in that turn. Time spent awaiting input inside a turn counts. Gaps between turns, restarts with no production and status-only checks are excluded. Concurrent agents do not add to elapsed time. Times are rounded separately.
- **Interaction.** Form replies count submitted answer groups, including approvals or permissions. The logs cannot establish hands-on editing time or count every manual intervention.
- **Tokens.** The CSV adds the local Codex `tokens_used` counters for the model chat and its direct agents. These counters include repeated cached input and sometimes status checks. They are snapshots. Raw usage records are incomplete for older runs. Do not use these numbers to calculate price or unique context size.

<a id="ru"></a>
## Методика

В таблицу вошли 13 утверждённых работ в v4-opt и v5-bugfix. Шкаф начали в v4 и доработали в v5. Для каждой строки брали последнюю поставку по реестру. Художественные решения, библиотека проекта, исправления и восстановление приложений влияют на результат.

- **Сетка и карты.** Каждый финальный FBX повторно импортировали в Blender 5.2.4 LTS. У всех 13 моделей две UV-развёртки и один слот материала. Для сетки сделан отдельный рендер треугольников. Кадрирование может отличаться от оригинала. Проверены размеры всех трёх PNG.
- **Плотность.** Сторону карты в пикселях умножили на корень из отношения суммы абсолютных площадей треугольников UV0 к сумме площадей в пространстве в см². Совмещённые острова учитываются для каждой поверхности. Средняя величина может скрывать локальное снижение, например на днище.
- **Время.** Формат таблицы — минуты и секунды. Для пяти раздельных запусков подготовка и производство занимали разные ходы чата. Для восьми непрерывных запусков граница приблизительно совпадает с отправкой окончательного утверждения разметки. Подготовка включает схему, опрос и разметку. Производство включает моделирование, UV, Painter, экспорт и проверку. Отдельные доработки шкафа, дивана и кушетки показаны в своей колонке. Правки в ходе первого запуска включены в его время. Паузы между запусками и служебные проверки исключены. Ожидание ответа внутри запуска осталось. Время параллельных агентов не суммировали. Округление по столбцам независимое.
- **Участие.** Посчитаны отправленные группы ответов, включая утверждения и разрешения. Точное число ручных правок из чатов установить нельзя.
- **Токены.** В CSV приведён снимок счётчиков `tokens_used` ведущего и всех прямых агентов чата. В них входят повторно прочитанные данные из кэша и иногда служебные проверки. Для ранних прогонов полные журналы расхода отсутствуют. Суммы нельзя переводить напрямую в стоимость или длину уникального контекста.
