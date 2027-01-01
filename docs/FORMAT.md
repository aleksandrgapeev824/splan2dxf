# SPLAN70 / SPLAN80 → DXF

[English](#english) · [Русский](#русский)

## English

These notes describe how the converter interprets the files it supports. Some fields are inferred from examples. See [reader.go](../internal/converter/reader.go) for byte boundaries and [dxf.go](../internal/converter/dxf.go) for rendering decisions.

The [v7 reader](../internal/converter/legacy7.go) handles the eight-byte header `07 53 50 4C 41 4E 37 30`. It has separate rules for short strings, parts, line tails, junction diameter and sheet settings. See [SPLAN70 notes and tests](SPLAN7.md#english). The rest of this section describes SPLAN80.

### Reading a sheet

The reader accepts the signature `07 53 50 4C 41 4E 38 30`. Numbers are little-endian. Points use two 32-bit floats in tenths of a millimetre. Text starts with a signed 32-bit count of UTF-16LE code units. Font names use a 32-bit length followed by a second, one-byte length and Latin-1 bytes.

Sheet, object, child and variable point counts store the **last index**. String lengths and multiline row counts store the **actual count**. Sheet dimensions are read as height then width in millimetres. The 32-bit integer at byte offset 11 counts document variable strings. It is followed by that many counted UTF-16LE strings.

A sheet ends with two guide arrays (last index, then one float32 per guide), 20 bytes of settings, a counted UTF-16LE description and 70 bytes of settings. This takes `102 + 4 × guides + 2 × description_units` bytes. Two empty guide arrays start with eight `FF` bytes. An empty footer can also have two trailing bytes. The reader validates metadata while excluding guide lines and descriptions from drawing geometry. It reads saved labels without running a variable evaluator. [Boundary tests](../internal/converter/reader_metadata_test.go)

Most records start with a 24-byte header including the type. Groups and components start directly with a type and child index. A component also has two text records without type bytes for the designator and value. Unknown types stop conversion of the source file with a byte offset.

### Export decisions

Each sheet produces one DXF 2010 (`AC1024`). Model coordinates are `(x / 10, sheet_height_mm - y / 10)`. Entity XDATA under `SPLAN8` records the source offset, kind, role and subindex.

The frame flag at byte 23 of the object header routes all visible parts of that object to `SP_FRAME`. Hidden component text stays on `SP_HIDDEN`.

Both tabs use the source sheet size in millimetres at 1:1. [Plot settings][plot] select drawing limits for Model and the layout for Layout1. [AutoCAD][area] only allows the latter in paper space. For a custom size, check the selected printer's paper list.

| Type, decimal | Output and limits |
| --- | --- |
| 1 | A full turn uses `CIRCLE` only if samples span both sides of the center on each axis and their radii agree within float32 rounding. Arcs stay open. Ellipses retain their sampled vertices. |
| 2, 5 | Rectangles and polygons use closed polylines, solid hatches or white-background masks as applicable. |
| 3, 10, 11 | Editable `TEXT` with Arial substitution. Frame direction controls rotation. Row spacing and character widths are estimates. Blank rows keep their place. |
| 4, 12 | Lines, polylines and cubic Bézier curves. Marker sizes and some dash patterns are approximate. |
| 6, 7 | DXF groups. Hidden component labels go on an off, non-plotting layer. |
| 8 | Filled junction dots. Electrical connectivity is not inferred. |
| 9 | A length-prefixed BMP inside a zlib stream becomes an external `IMAGE` reference. Keep the BMP beside the DXF. |

For filled shapes (1, 2, 5), the [first two bytes after the type][flags] are independent. With [`noOutline = 1`][pen] and `noFill = 0`, only the fill or mask is visible, even if the saved pen width is positive.

Type 12 follows the [OpenLoch reader][bezier] convention. Each cubic segment adds two controls and an endpoint after the initial point. The converter writes a [`SPLINE`][spline] with triple interior knots. Chains longer than 10,920 segments split at a shared endpoint to keep the knot count within [16 bits][codes]. Incomplete chains fall back to straight segments.

### Extending support

Create a small synthetic record in [reader_test.go](../internal/converter/reader_test.go). Follow it with a known line to catch alignment errors. Test truncation and invalid counts before adding the mapping in [dxf_test.go](../internal/converter/dxf_test.go). Check coordinates, layer, entity type and warnings. Keep user data out of fixtures. Run `go test ./...` and `go vet ./...`. Compare the result with a reference print when available.

## Русский

Здесь описано, как конвертер читает поддерживаемые файлы. Назначение части полей установлено по примерам. Границы записей заданы в [reader.go](../internal/converter/reader.go), правила построения чертежа — в [dxf.go](../internal/converter/dxf.go).

[Модуль версии 7](../internal/converter/legacy7.go) распознаёт заголовок `07 53 50 4C 41 4E 37 30`. В нём отдельно обрабатываются короткие строки, компоненты, поля линий, диаметры узлов и параметры листа. См. [особенности и проверки SPLAN70](SPLAN7.md#русский). Ниже описан SPLAN80.

### Чтение листа

Сигнатура файла — `07 53 50 4C 41 4E 38 30`. Числа записаны младшим байтом вперёд. Точка хранится как пара 32-битных чисел с плавающей запятой в десятых долях миллиметра. Перед текстом стоит 32-битное знаковое число кодовых единиц UTF-16LE. Для имени шрифта длина указана дважды, в четырёх байтах и в одном, затем идут байты Latin-1.

Для листов, объектов, вложенных элементов и массивов точек переменной длины записан **индекс последнего элемента**. Для строк и количества строк в текстовом блоке записано **фактическое количество**. Сначала читается высота листа, затем ширина в миллиметрах. По смещению 11 от начала файла хранится 32-битное количество строк переменных проекта. Далее идут сами строки UTF-16LE с длинами.

В конце листа записаны два массива направляющих (последний индекс и координаты float32), 20 байт настроек, строка описания UTF-16LE с длиной и 70 байт настроек. Общая длина в байтах равна `102 + 4 × число направляющих + 2 × число кодовых единиц описания`. Два пустых массива начинаются с восьми байтов `FF`. Для пустого окончания поддержан также вариант с двумя дополнительными байтами. Направляющие и описание проверяются при чтении и исключаются из геометрии. Конвертер использует сохранённые значения надписей без вычисления переменных. [Граничные тесты](../internal/converter/reader_metadata_test.go)

У большинства объектов заголовок занимает 24 байта вместе с типом. У групп и компонентов сразу за типом идёт индекс последнего дочернего элемента. У компонента есть две дополнительные текстовые записи без байта типа для обозначения и номинала. При неизвестном типе конвертер останавливает обработку файла и сообщает смещение в байтах.

### Экспорт

Каждый лист сохраняется в отдельный DXF 2010 (`AC1024`). Координаты в пространстве модели вычисляются по формуле `(x / 10, высота_листа_мм - y / 10)`. В расширенных данных XDATA с именем `SPLAN8` сохраняются смещение исходной записи, тип, назначение и индекс элемента.

Если в заголовке объекта установлен флаг рамки (смещение 23), все его видимые части попадают на `SP_FRAME`. Скрытый текст компонента остаётся на `SP_HIDDEN`.

На обеих вкладках задан исходный размер листа в миллиметрах и масштаб 1:1. В [параметрах печати][plot] для Model выбраны лимиты чертежа, для Layout1 — весь лист. Второй режим [AutoCAD][area] допускает только в пространстве листа. Для нестандартного формата проверьте список размеров бумаги у выбранного принтера.

| Тип в десятичной записи | Результат и ограничения |
| --- | --- |
| 1 | Полный оборот даёт `CIRCLE`, если вершины лежат по обе стороны от центра по каждой оси, а радиусы совпадают с учётом округления float32. Дуги остаются разомкнутыми. Эллипсы сохраняют исходные вершины. |
| 2, 5 | Для прямоугольников и многоугольников используются замкнутые полилинии, сплошная заливка или маска белого фона. |
| 3, 10, 11 | Надписи остаются редактируемыми объектами `TEXT`. Шрифт заменяется на Arial. Поворот задаёт рамка. Ширина символов и межстрочный интервал приблизительны. Пустые строки сохраняют своё место. |
| 4, 12 | Отрезки, полилинии и кубические кривые Безье. Размеры маркеров и часть штриховых линий воспроизводятся приблизительно. |
| 6, 7 | Группы DXF. Скрытые подписи компонентов попадают на выключенный слой без печати. |
| 8 | Точки соединения с заливкой. Конвертер не вычисляет электрические связи. |
| 9 | Поток zlib содержит длину и данные BMP. В DXF создаётся внешняя ссылка `IMAGE`. Файл BMP нужно хранить рядом с чертежом. |

У фигур с заливкой (1, 2, 5) [два байта после типа][flags] отдельно задают видимость контура и заливки. При [`noOutline = 1`][pen] и `noFill = 0` видна только заливка или маска, даже если сохранена ненулевая толщина линии.

Запись типа 12 читается так же, как в [OpenLoch][bezier]. После начальной точки каждый сегмент задают две управляющие точки и конечная точка. В DXF получается [`SPLINE`][spline] с тройными внутренними узлами. Цепочки длиннее 10 920 сегментов делятся в общей точке, чтобы число узлов укладывалось в [16 бит][codes]. Неполные цепочки передаются отрезками.

### Как добавить поддержку объекта

Создайте короткий искусственный пример в [reader_test.go](../internal/converter/reader_test.go). Поместите после новой записи известный отрезок, чтобы обнаружить ошибку в её длине. Проверьте обрыв файла и неверные счётчики. В [dxf_test.go](../internal/converter/dxf_test.go) проверьте координаты, слой, тип объекта и предупреждения. Исключите из тестов пользовательские данные. Запустите `go test ./...` и `go vet ./...`. Если есть эталонная распечатка, сравните её с полученным чертежом.

## Line ends · Окончания линий

Bytes 5 and 6 of the path tail specify the start and end shapes. Byte 7 selects a size. We cross-checked [the OpenLoch description](https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/docs/modules/schematic.md#L96) with a chart in ABACOM Viewer. The chart covers all 12 codes at 5 sizes and 4 widths (0.1, 0.2, 0.5 and 1 mm). For codes 2, 3 and 5 we also compared enlarged samples at 20 pixels/mm. The measurements are screen estimates. Filled DXF polygons, corners and pen edges may differ in print.

Байты 5 и 6 хвоста записи задают форму начала и конца линии. Байт 7 выбирает размер. Сопоставили описание OpenLoch с таблицей в ABACOM Viewer. Проверили 12 кодов при 5 размерах и 4 толщинах (0,1, 0,2, 0,5 и 1 мм). Для кодов 2, 3 и 5 дополнительно измерили увеличенные образцы при 20 пикселях на миллиметр. Размеры оценены по экрану. На печати возможны отличия на углах, краях штриха и границах заливок.

| Code | Shape / Вид | DXF |
| --- | --- | --- |
| 1 | Hollow triangle / Полый треугольник | WIPEOUT + LWPOLYLINE |
| 2 | Filled triangle / Закрашенный треугольник | SOLID |
| 3 | Two open wings / Два штриха без основания | LWPOLYLINE |
| 4 | Hollow circle / Окружность | WIPEOUT + CIRCLE |
| 5 | Filled circle / Круг | HATCH |
| 6 | Hollow diamond / Полый ромб | WIPEOUT + LWPOLYLINE |
| 7 | Filled diamond / Закрашенный ромб | SOLID |
| 8 | Hollow square / Полый квадрат | WIPEOUT + LWPOLYLINE |
| 9 | Filled square / Закрашенный квадрат | SOLID |
| 10 | Bar / Поперечная черта | LINE |
| 11 | Reverse filled triangle / Обратный закрашенный треугольник | SOLID |
| 12 | Reverse hollow triangle / Обратный полый треугольник | WIPEOUT + LWPOLYLINE |

[Geometry / Геометрия](../internal/converter/markers.go) · [Chart checks / Проверки размеров](../internal/converter/marker_test.go)

[plot]: https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-DXF/files/GUID-1113675E-AB07-4567-801A-310CDE0D56E9.htm
[area]: https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-ActiveX-Reference/files/GUID-8C7BADF4-C201-4554-9E23-76DC5A60D787.htm
[flags]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/records.cpp#L154-L156
[pen]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L146-L155
[bezier]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L190-L194
[spline]: https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-DXF/files/GUID-E1F884F8-AA90-4864-A215-3182D47A9C74.htm
[codes]: https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-DXF/files/GUID-2553CF98-44F6-4828-82DD-FE3BC7448113.htm
