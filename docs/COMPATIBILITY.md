# Compatibility · Совместимость

[English](#english) · [Русский](#русский) · [Limits / Лимиты](LIMITS.md)

## English

### Before printing or sending

1. Open each DXF in the target CAD program. Check the paper dimensions and one known distance in model space. Model units are millimetres. The paper-space viewport is 1:1. Disable automatic fit when checking a print at the original scale.
2. Check labels with subscripts, Cyrillic, Greek and mathematical symbols. The converter uses editable Arial-based TEXT. Long labels may consist of several adjacent objects. Different fonts and FIT implementations can change spacing.
3. Compare arrowheads, connector dots, masking, fills and curves with a reference print. The converter does not infer an electrical netlist. Dash patterns, marker sizes, striped lines and sampled arcs can differ. A reader without WIPEOUT support may show wires under symbols. Zero-length paths and fills without area can be skipped with a warning.
4. If a drawing references images, send all adjacent generated BMPs or use `--zip`. Extract each ZIP into its own folder. The program reads supported Windows BMP payloads inside SPLAN80, including indexed, RGB, bitfield and RLE variants. A malformed or unsupported image stops export of that project.
5. A batch continues after an error. Check the summary. With `--quiet`, record the complete list of paths and warnings. Existing drawings are kept. On a late save conflict the converter attempts to undo its own new files and preserves modified files. Interrupted power or blocked deletion can leave files behind.

### What is tested

[Automated checks](../verification/README.md) read back generated drawings and archives. They verify a selection of geometry, text, metadata and error paths. Desktop AutoCAD and exact print fidelity require a separate visual check.

**AutoCAD 2024 Core Console.** Terminal spacing was 34 mm in [demo.dxf](../examples/demo.dxf) and 102 mm in [indicator.dxf](../examples/indicator.dxf). Moving R1 left a 5 mm gap at the wire. The [two reports](AUTOCAD.md#english) cover command-line selection and PDF plots.

**FreeCAD 1.0.0 · Debian 13.** If labels look too large, set the Draft annotation scale multiplier to **1** and import a fresh copy with text enabled. In our [two example imports](../verification/README.md#freecad), all 8 and 66 strings matched and the terminal distances stayed at 34 and 102 mm. Changing the multiplier from 1 to 10 enlarged the scene font size tenfold. Inspect fills and layout separately.

**KOMPAS-3D v24 · testing requested.** Our [FRW and CDW guide](https://oopssec.github.io/splan2dxf/splan-to-kompas/) follows [ASCON’s import settings](https://help.ascon.ru/KOMPAS/24/ru-RU/idd_dialog_par_readdxf.html). No KOMPAS run has been confirmed. Select a graphic document, then read model space at scale 1 in millimetres. Keep source layers. The browser can save a second DXF omitting entities on SP_FRAME, including marked title blocks and tables. It does not remove borders drawn on other layers or change the full sheet. The A4 example has 162 model entities in the full file and 63 in the copy. Check junctions, arrows and text against the full [PDF](../examples/indicator.pdf).

**FreeCAD import limitations.** The native 1.0.0 reader changed six text angles on the A4 sample. We could not match the four junction faces or the six arrowheads in the imported geometry. See the [experimental FCStd import and checks](../verification/README.md#fcstd) for Debian 13.

### Independent DXF readers

Version 1.2.1 converted eight public SPL8 files into 24 DXF sheets. We compared the reader outputs against the DXF records, including 8,502 model-space entities and 3,229 text labels. The counts below exclude paper-space viewports and image definitions.

| Reader | Entities returned | Result |
| --- | ---: | --- |
| libdxfrw from LibreCAD 2.2.1.6 | 8,406 | All labels and 13 image references matched. No WIPEOUT callbacks for the 96 masks. |
| dxflib 3.26.4 | 8,406 | Same label and image results. All 96 masks were absent. |
| GDAL/OGR 3.10.3 | 8,393 | Skipped the masks and 13 IMAGE entities. All labels matched after forcing UTF-8. |

**LibreCAD printing.** LibreCAD 2.2.0.2 on Debian exported all 24 sheets to PDF, including all 13 images. On [demo.dxf](../examples/demo.dxf), the default font mapping printed diamonds in place of Cyrillic letters and Ω.

Before conversion, select the **LibreCAD** checkbox in the browser or pass `--librecad` on the command line. This optional mode gives all TEXT labels one shared style, `lc_opengost-ar`. The PDF then showed `+5 В`, `Ключ`, `Красный` and `330 Ω` correctly. Bold and italic distinctions are lost. The four custom dash and dot patterns use the names DASHED2, DASHED, DOT2 and DOT. Dash lengths depend on the CAD reader. Check that the font is available and review spacing and symbols before printing.

**Missing symbols.** Check the output in print preview. The [stock font](https://github.com/LibreCAD/LibreCAD/blob/v2.2.1.7/librecad/support/fonts/lc_opengost-ar.lff) in 2.2.0.2 and 2.2.1.7 contains Ω, µ, μ, ⌀ and ±. It lacks ⏚, ⎓ and →. In LibreCAD mode the converter warns about visible labels outside this repertoire and preserves their text. A replacement font may cover a different set. The browser can use several fallback fonts in one line.

To repeat the print check, run these commands from the repository root with a fresh output directory. Inspect `check/demo.pdf`.

```sh
./splan2dxf --quiet --librecad -o check examples/demo.spl8
librecad dxf2pdf -s 1 check/demo.dxf
```

**GDAL text.** The converter writes DXF 2010 in UTF-8. With default GDAL settings, all 912 labels containing non-ASCII characters were decoded incorrectly. In this version, `-oo ENCODING=UTF-8` did not fix the demo. Use `--config DXF_ENCODING UTF-8`. From the repository root, the first command lists all eight labels, including `Ключ` and `330 Ω`. The second checks all labels, 26 features and 34 mm between the terminals using only Python's standard library and `ogrinfo`.

```sh
ogrinfo --config DXF_ENCODING UTF-8 -ro -al -geom=NO -where "Layer='SP_TEXT'" examples/demo.dxf
python verification/check_gdal.py
```

## Русский

### Перед печатью или отправкой

1. Откройте каждый DXF в нужной САПР. Сверьте формат бумаги и один известный размер в модели. Единицы измерения — миллиметры. Масштаб видового экрана на листе — 1:1. Для печати в натуральную величину отключите автоматическую подгонку.
2. Проверьте индексы, кириллицу, греческие буквы и математические символы. Надписи сохраняются как редактируемые объекты TEXT с заменой шрифта на Arial. Длинные подписи могут состоять из нескольких объектов. Интервалы зависят от шрифтов и реализации выравнивания FIT.
3. Сопоставьте стрелки, точки соединений, маски, заливки и дуги с образцом. Электрические связи автоматически не проверяются. Штрихи, размеры маркеров, полосатые линии и дуги по вершинам могут отличаться. В просмотрщиках без WIPEOUT провода могут просвечивать сквозь обозначения. Линии нулевой длины и заливки без площади могут пропускаться с предупреждением.
4. Пересылайте связанные BMP вместе с DXF или используйте `--zip`. Распаковывайте проекты в разные папки. Конвертер читает поддерживаемые варианты встроенных BMP Windows с палитрой, RGB, битовыми масками и RLE. При повреждённом или неподдерживаемом изображении экспорт проекта останавливается.
5. При ошибке одного проекта остальные обрабатываются дальше. Проверьте сводку. Параметр `--quiet` выводит полный список путей и ошибок. При конфликте имён программа пытается удалить только что созданные файлы и сохраняет изменённые. При аварийном выключении или блокировке удаления отдельные файлы могут остаться.

### Что проверяется

[Автоматические тесты](../verification/README.md) заново открывают чертежи и архивы, сверяют геометрию, надписи, служебные записи и обработку ошибок. Для проверки вида в настольном AutoCAD и качества печати нужен визуальный контроль.

**AutoCAD 2024 Core Console.** Между центрами клемм в [demo.dxf](../examples/demo.dxf) получилось 34 мм, в [indicator.dxf](../examples/indicator.dxf) — 102 мм. После сдвига R1 между проводом и резистором остался зазор 5 мм. В [обоих отчётах](AUTOCAD.md#русский) описаны проверки через командную строку и вывод в PDF.

**FreeCAD 1.0.0 · Debian 13.** Если надписи слишком крупные, задайте в Draft множитель масштаба аннотаций **1** и заново импортируйте копию с включённым чтением текста. В [двух примерах](../verification/README.md#freecad) совпали все 8 и 66 надписей. При смене множителя с 1 на 10 расстояния между клеммами остались 34 и 102 мм, а размер шрифта в сцене вырос в десять раз. Отдельно проверьте заливки и оформление листа.

**КОМПАС-3D v24 · нужна проверка.** [Инструкция по FRW и CDW](https://oopssec.github.io/splan2dxf/ru/splan-v-kompas/) составлена по [справке АСКОН](https://help.ascon.ru/KOMPAS/24/ru-RU/idd_dialog_par_readdxf.html). Открытие примеров в КОМПАС пока не подтверждено. Для схемы выбирайте графический документ, затем пространство модели DXF, миллиметры, масштаб 1 и исходные слои. В просмотрщике на сайте можно скачать отдельную копию DXF без объектов слоя SP_FRAME. Это могут быть штамп и таблицы. Рамка из обычных линий на других слоях останется. На А4 в полном DXF 162 объекта модели, в копии 63. Сверьте точки соединения, стрелки и надписи с [исходным PDF](../examples/indicator.pdf).

**Ограничения FreeCAD.** При обычном импорте в версии 1.0.0 у шести надписей на А4 изменились углы. В полученной геометрии не удалось найти заливки четырёх узлов и шести стрелок. Для Debian 13 есть [экспериментальный импорт в FCStd с проверкой](../verification/README.md#fcstd).

### Независимые программы чтения DXF

Версия 1.2.1 преобразовала восемь общедоступных файлов SPL8 в 24 листа DXF. Результаты чтения сверили с записями DXF. В пространстве модели было 8502 объекта, включая 3229 надписей. Видовые экраны листа и определения изображений в подсчёт не входят.

| Средство чтения | Получено объектов | Результат |
| --- | ---: | --- |
| libdxfrw из LibreCAD 2.2.1.6 | 8406 | Совпали все надписи и 13 ссылок на изображения. Библиотека пропустила 96 масок WIPEOUT. |
| dxflib 3.26.4 | 8406 | Надписи и ссылки также совпали. Все 96 масок пропущены. |
| GDAL/OGR 3.10.3 | 8393 | Пропущены маски и 13 объектов IMAGE. При явном выборе UTF-8 совпали все надписи. |

**Печать в LibreCAD.** LibreCAD 2.2.0.2 в Debian создал PDF для каждого из 24 листов. В PDF вошли все 13 изображений. При печати [demo.dxf](../examples/demo.dxf) с настройками по умолчанию вместо кириллицы и Ω появились ромбы.

Перед конвертацией поставьте флажок **LibreCAD** в браузере или добавьте параметр `--librecad` в командной строке. Этот режим включается по выбору и задаёт всем надписям TEXT общий стиль `lc_opengost-ar`. В полученном PDF правильно отображались `+5 В`, `Ключ`, `Красный` и `330 Ω`. Различия между обычным, полужирным и курсивным начертаниями исчезают. Для штриховых и точечных линий используются имена DASHED2, DASHED, DOT2 и DOT. Длина штриха зависит от САПР. Перед печатью проверьте наличие шрифта, интервалы и символы.

**Пропущенные знаки.** В [штатном шрифте](https://github.com/LibreCAD/LibreCAD/blob/v2.2.1.7/librecad/support/fonts/lc_opengost-ar.lff) версий 2.2.0.2 и 2.2.1.7 есть Ω, µ, μ, ⌀ и ±. Знаков ⏚, ⎓ и → в нём нет. В режиме LibreCAD конвертер предупредит о недостающих символах в видимых надписях и сохранит исходный текст. Проверьте лист перед печатью. Браузер может подставить несколько шрифтов в одной строке, а в САПР такую замену иногда приходится делать вручную.

Для повторной проверки запустите эти команды из корня проекта. Используйте новую папку для результата и откройте `check/demo.pdf`.

```sh
./splan2dxf --quiet --librecad -o check examples/demo.spl8
librecad dxf2pdf -s 1 check/demo.dxf
```

**Текст в GDAL.** Конвертер записывает DXF 2010 в UTF-8. При стандартных настройках GDAL исказились все 912 надписей с символами за пределами ASCII. В этой версии `-oo ENCODING=UTF-8` не исправил вывод примера. Используйте `--config DXF_ENCODING UTF-8`. Запустите обе команды из корня проекта. Первая выводит восемь надписей, в том числе `Ключ` и `330 Ω`. Вторая проверяет их содержимое, число объектов (26) и расстояние между клеммами (34 мм). Для проверки нужны только стандартная библиотека Python и `ogrinfo`.

```sh
ogrinfo --config DXF_ENCODING UTF-8 -ro -al -geom=NO -where "Layer='SP_TEXT'" examples/demo.dxf
python verification/check_gdal.py
```

## References · Источники

- [ABACOM sPlan 8 manual](https://www.abacom-online.de/PDF/sPlan80_UK.pdf) · [DXF discussion](https://forum.abacom-online.de/phpBB3/viewtopic.php?t=5773)
- [Autodesk DXF string encoding](https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-DXF/files/GUID-2553CF98-44F6-4828-82DD-FE3BC7448113.htm) · [AcDbText::setTextString](https://help.autodesk.com/view/OARX/2026/ENU/?guid=OARX-RefGuide-AcDbText__setTextString_ACHAR_)
- [Microsoft BMP header](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapfileheader) · [DIB pixel layout](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapinfoheader) · [RLE compression](https://learn.microsoft.com/en-us/windows/win32/gdi/bitmap-compression)
- [GDAL DXF driver](https://gdal.org/en/stable/drivers/vector/dxf.html)
- Reference prints / Печатные образцы · [Software.pdf](https://github.com/fkrenn12/BLDC-Drive-6-sector-commutation/blob/main/sPlan/Software.pdf) · [Э1.png](https://github.com/Lapchik-RTC/doc/blob/main/%D0%AD1/%D0%AD1.png)
- Public test files / Публичные примеры · [CallidusRobot](https://github.com/CallidusRobot/Documentation) · [Lapchik-RTC](https://github.com/Lapchik-RTC/doc) · [Press-P-477A](https://github.com/volodyaredsun/Press-P-477A/tree/main/02-SCHEMES) · [BLDC drive](https://github.com/fkrenn12/BLDC-Drive-6-sector-commutation/tree/main/sPlan)
