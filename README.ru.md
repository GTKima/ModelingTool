# ModelingTool · GodTierStudio

**[Скачать v6-public.zip](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/v6-public.zip)** · [English](README.md) · [Все 13 примеров](examples/README.md) · [Таблица CSV](examples/metrics.csv) · [Настройка](docs/setup.md#ru)

Инструмент для создания статичных игровых моделей по референсу в Codex, Blender и Substance 3D Painter. Ты утверждаешь схему, выбираешь технические параметры и проверяешь нумерованную разметку деталей. В комплект входят инструкции для агентов, проверка сетки, скрипт для Painter и исправленный MCP.

| Референс | Рендер | Сетка FBX |
|:---:|:---:|:---:|
| [![Каминные часы · Референс](examples/DEC_003/reference.png)](examples/DEC_003/reference.png) | [![Каминные часы · Рендер](examples/DEC_003/render.png)](examples/DEC_003/render.png) | [![Каминные часы · Сетка](examples/DEC_003/wireframe.png)](examples/DEC_003/wireframe.png) |
| [![Диван-канапе · Референс](examples/US-FUR-004/reference.png)](examples/US-FUR-004/reference.png) | [![Диван-канапе · Рендер](examples/US-FUR-004/render.png)](examples/US-FUR-004/render.png) | [![Диван-канапе · Сетка](examples/US-FUR-004/wireframe.png)](examples/US-FUR-004/wireframe.png) |
| [![Парадный шкаф · Референс](examples/US-FUR-003/reference.png)](examples/US-FUR-003/reference.png) | [![Парадный шкаф · Рендер](examples/US-FUR-003/render.png)](examples/US-FUR-003/render.png) | [![Парадный шкаф · Сетка](examples/US-FUR-003/wireframe.png)](examples/US-FUR-003/wireframe.png) |

На примерах часов, дивана и шкафа можно сравнить исходное изображение, результат и треугольники игрового FBX. Нажми на изображение, чтобы увидеть его полностью.

## Быстрый старт

1. [Скачай `v6-public.zip`](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/v6-public.zip). Для сборки из репозитория запусти `python scripts/package.py`. Архив появится в `dist/`. Можно работать прямо из папки репозитория.
2. Создай отдельный локальный чат Codex для модели. Приложи архив и референс. Проверенная на проектах конфигурация — Windows, Blender **5.2.4 LTS** и Substance 3D Painter **12.1.3**. [Зависимости и разрешения](docs/setup.md#ru).
3. Отправь сообщение.

> Выполни инструкцию ru/AGENTS.md из архива по приложенному референсу.

Агент покажет схему, проведёт опрос и предложит разметку геометрии, рельефа и цвета. После согласования он перейдёт к моделированию. На блокинге и финальной проверке нужно повторно сверить важные детали с оригиналом. Для Painter используется MCP из комплекта. На управление интерфейсом требуется отдельное разрешение.

**Результат** · BLEND с упакованными текстурами, статичный FBX и три PNG-карты BaseColor, ORM и Normal DirectX. Редактируемый проект Painter хранится отдельно. Импорт и проверка в UE5 остаются за пользователем.

**[Оставить отзыв о тесте](https://github.com/GTKima/ModelingTool/issues/new?template=feedback-ru.yml)** · Расскажи, до какого этапа удалось дойти, даже если возникла ошибка при запуске. Отзыв увидят все.

## Результаты прошлых версий

В 13 утверждённых моделях от **3 384 до 29 704 треугольников**. Медиана времени в чатах с подготовкой и отдельными доработками составила **61,8 минуты**. Модели создавались в v4-opt и v5-bugfix, часть с библиотекой материалов проекта. Для v6-public усилили визуальную проверку. Время полного цикла новой версии ещё не измеряли.

[Скачай галерею](https://github.com/GTKima/ModelingTool/releases/download/v1.0.0/ModelingTool-gallery.zip), распакуй архив и открой `examples/gallery.html` в браузере. В ней только референсы, рендеры, сетки и показатели.

[Как считали](docs/method.md#ru) · [Инструкция](ru/AGENTS.md) · [Скрипты](pipeline/README.md) · [Изменения](CHANGELOG.md) · [Авторы и права](NOTICE.md)

## Лицензии и авторство

© 2026 **GodTierStudio** · [Область действия лицензий](LICENSE) · [Как указать авторство](NOTICE.md)

Собственный код проекта — [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt). Инструкции и документация — [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Коннектор Painter](SubstancePainterMCP/LICENSE) сохраняет MIT и указание автора elliezu. Изображения примеров и фирменная символика исключены из этих лицензий. Само использование ModelingTool не требует упоминания студии в титрах игры.
