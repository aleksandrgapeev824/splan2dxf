# DXF verification · Проверка DXF

## English

[SPLAN70 fixtures, comparison method and results](../docs/SPLAN7.md#english) · The browser check also opens the standalone HTML offline and verifies code page changes in searches, DXF and PDF.

Run the Go unit tests from the repository root with `go test ./...`. They exercise the reader, DXF writer, file handling and command line. The optional end-to-end test below runs the compiled converter and reads the results with ezdxf. Use Python 3.10 or later for the verification scripts.

```sh
go build -buildvcs=false -trimpath -o splan2dxf .
python -m pip install -r verification/requirements.txt
python verification/verify.py ./splan2dxf
```

On Windows use `go build -buildvcs=false -trimpath -o splan2dxf.exe .` and `python verification/verify.py .\splan2dxf.exe`. You can also pass the path to an existing executable. The test supplies `--quiet` automatically. To reproduce the [German quick start](../docs/QUICKSTART.de.md) with PowerShell 7, run `python verification/verify.py --powershell .\build\SPlan8ToDXF.exe` after extracting the ZIP into `build`. The test uses a synthetic SPL7 path with spaces and checks that the DXF contains “Größe 10 µF”. It does not exercise localized Windows menus.

The script generates 21 synthetic projects in a temporary directory, runs a batch conversion and reopens all 24 output sheets. It checks the DXF audit, units, paper size, viewport scale, selected coordinates and colors, group membership, Unicode, visibility, image references and source offsets. Another 24 malformed projects must fail individually with exit code 1, unchanged inputs and no partial outputs. A separate two-sheet project is packaged twice. The test checks both ZIPs, reopens all four sheets after moving them and verifies the shared BMP. Malformed projects are rejected in both modes. The directory is removed automatically.

These tests check the generated records and values. They do not establish visual equivalence in every CAD application or support for every sPlan feature.

### Optional SVG comparison

[compare_svg.py](compare_svg.py) reads [demo.dxf](../examples/demo.dxf) and runs two Inkscape 1.4 extensions on [demo.svg](../examples/demo.svg) with default settings. **The SVG is a preview generated from the DXF with an added grid. It was not exported by sPlan.** With ezdxf installed, run this command from the repository root.

```sh
python verification/compare_svg.py --python /usr/bin/python3 --extensions /usr/share/inkscape/extensions
```

Adjust the paths for your installation. The extension interpreter needs Inkscape's Python dependencies. Use `--pythonpath` to specify their directory for those two processes only. Before audit, ezdxf counted **8 model-space TEXT entities and 3 GROUP objects** in the direct DXF. Both SVG exports, R12 (`dxf12_outlines.py`) and R14 (`dxf_outlines.py`), had **0 of each**. Results apply only to this sample and these settings.

## Русский

[Проверка SPLAN70 и результаты](../docs/SPLAN7.md#русский) · Браузерный тест также открывает автономный HTML без сети и проверяет смену кодировки в поиске, DXF и PDF.

Запустите модульные тесты из корня репозитория командой `go test ./...`. Они проверяют чтение схемы, запись DXF, работу с файлами и командную строку. Для дополнительной проверки готовой программы нужен Python 3.10 или новее и библиотека ezdxf.

```powershell
go build -buildvcs=false -trimpath -o splan2dxf.exe .
python -m pip install -r verification/requirements.txt
python verification/verify.py .\splan2dxf.exe
```

В Linux и macOS используйте команды из английского раздела. Можно передать путь к уже собранной программе. Скрипт сам добавит параметр `--quiet`. Чтобы проверить команду из [немецкой инструкции](../docs/QUICKSTART.de.md) в PowerShell 7, распакуйте архив в `build` и выполните `python verification/verify.py --powershell .\build\SPlan8ToDXF.exe`. Тест создаёт учебный файл SPL7 с пробелами в пути и проверяет надпись «Größe 10 µF» в DXF. Пункты меню немецкой Windows нужно проверить отдельно.

Скрипт создаёт во временной папке 21 тестовый проект, запускает пакетную конвертацию и открывает все 24 листа DXF. Проверка охватывает структуру DXF, единицы измерения, формат листа, масштаб видового экрана, контрольные координаты и цвета, группы, текст, видимость, ссылки на BMP и адреса исходных записей. Ещё 24 файла с ошибками программа должна отклонить по отдельности с кодом 1. Исходники должны остаться без изменений, а частичные результаты не должны появиться. Отдельный двухлистовой проект архивируется дважды. Скрипт проверяет оба ZIP, повторно открывает все четыре листа после переноса и сверяет общий BMP. Повреждённые проекты проверяются в обоих режимах. После проверки временная папка удаляется.

Тесты проверяют записи и их значения. Внешний вид схемы в конкретной САПР и поддержку других возможностей sPlan нужно проверять отдельно.

### Дополнительное сравнение с SVG

Скрипт [compare_svg.py](compare_svg.py) читает [demo.dxf](../examples/demo.dxf) и запускает два расширения Inkscape 1.4 для [demo.svg](../examples/demo.svg) с настройками по умолчанию. **Этот SVG создан из DXF для предварительного просмотра. В него добавлена сетка. Экспорт из sPlan здесь не проверяется.** Установив ezdxf, выполните команду из корня репозитория.

```sh
python verification/compare_svg.py --python /usr/bin/python3 --extensions /usr/share/inkscape/extensions
```

Укажите свои пути к Python с зависимостями Inkscape и к каталогу расширений. Параметр `--pythonpath` задаёт каталог модулей только для двух дочерних процессов. До аудита ezdxf насчитал в исходном DXF **8 объектов TEXT в модели и 3 группы GROUP**. После обработки SVG расширениями R12 (`dxf12_outlines.py`) и R14 (`dxf_outlines.py`) оба значения в каждом файле равны **нулю**. Результат относится только к этому примеру и этим настройкам.

## DXF regression

[The test](dxf_regression.py) runs the built converter on `demo.spl8`, `indicator.spl8` and `variants.spl8`. It checks all five sheets and both published DXF examples. Four sheets retain the v1.11.0 baseline. The A4 reference changed in v1.13.2, with two document number separators and ten lineweights on the frame layer updated. The browser check uses the same references for sheets 3 and 1. Only the [six generated HEADER values](../docs/ROADMAP.md#baseline) may vary. Group codes, other sections, whitespace and line endings remain part of the comparison.

[Скрипт](dxf_regression.py) запускает собранную программу на примерах `demo.spl8`, `indicator.spl8` и `variants.spl8`. Он сверяет пять листов и два опубликованных примера DXF. Для четырёх листов сохранены эталоны 1.11.0. На листе А4 в версии 1.13.2 изменились два разделителя в обозначениях документа и толщина десяти линий оформления. Браузерный тест использует те же эталоны для листов 3 и 1. Меняться могут только [шесть значений в HEADER](../docs/ROADMAP.md#baseline). Коды групп, остальные разделы, пробелы и переводы строк учитываются.

```sh
python verification/dxf_regression.py ./splan2dxf
```

```powershell
python verification/dxf_regression.py ./build/SPlan8ToDXF.exe
```

Before updating a reference, convert the same inputs into two empty folders with the old and new builds. Compare the DXF and BMP files by relative path. For a changed DXF the script reports the first differing line. Review each change before replacing a digest.

Перед обновлением эталона обработайте одни и те же схемы старой и новой сборкой в двух пустых папках. Скрипт сравнит DXF и BMP по относительным путям и укажет первую отличающуюся строку DXF. Проверьте каждое изменение до замены контрольной суммы.

```sh
python verification/dxf_regression.py --compare old new
```

## FreeCAD

On Debian 13 with FreeCAD 1.0.0 installed, run the [optional import check](check_freecad.py) from the repository root in a separate process. It uses the system Python and a temporary profile. It does not run in CI.

На Debian 13 с установленным FreeCAD 1.0.0 запустите проверку из корня репозитория отдельным процессом. Скрипт использует системный Python и временный профиль. В CI эта проверка не входит.

```sh
/usr/bin/python3 -I verification/check_freecad.py examples
```

| Example / Пример | Terminal centres / Центры клемм, mm | Distance / Расстояние, mm | Matching labels / Совпавшие надписи |
| --- | --- | ---: | ---: |
| [demo.dxf](../examples/demo.dxf) | (14, 20), (14, 54) | 34 | 8/8 |
| [indicator.dxf](../examples/indicator.dxf) | (36, 153), (36, 255) | 102 | 66/66 |

The C++ importer reads each file twice with text enabled. With the Draft scale multiplier set to 10 instead of 1, all 74 Coin scene font sizes grew tenfold. Base font sizes and terminal centres stayed the same. See [FreeCAD #30043](https://github.com/FreeCAD/FreeCAD/issues/30043). The script reports the ratio so a fix in a later importer can be distinguished from a geometry or text error. The 0.001 mm tolerance applies only to these fixtures.

Импортёр C++ дважды читает каждый файл с включённым текстом. При смене множителя Draft с 1 на 10 размер шрифта в графе сцены Coin вырос в десять раз у всех 74 надписей. Базовые размеры шрифтов и центры клемм не изменились. Скрипт выводит отношение размеров, чтобы отличить исправление в новой версии от ошибки в геометрии или содержимом текста. Порог 0,001 мм выбран для этих примеров.

FreeCAD reported unsupported HATCH, SOLID, VIEWPORT and hidden layers. The test checks string values with duplicates and terminal positions. Text placement, fills, grouping, rendering and paper scale need a separate check.

FreeCAD предупредил об ограничениях для HATCH, SOLID, VIEWPORT и скрытых слоёв. Проверяются строки с учётом повторов и координаты клемм. Расположение надписей, заливки, группы, внешний вид и масштаб печати нужно проверить отдельно.

## FCStd

**Literal text.** The importer decodes the converter’s caret and percent escapes once in the temporary DXF. The [regression test](test_splan_freecad.py) reopens the FCStd and checks text, anchors and angles, including `x^2`, `U^ 2`, `100%%`, `%%D`, `10%` and Cyrillic.

**Спецсимволы.** Импортёр один раз снимает экранирование знаков `^` и `%` во временном DXF. [Тест](test_splan_freecad.py) повторно открывает FCStd и сверяет надписи, координаты и углы, в том числе для `x^2`, `U^ 2`, `100%%`, `%%D`, `10%` и кириллицы.

**Experimental · Debian 13 and FreeCAD 1.0.0 only.** The optional [local importer](splan_freecad.py) reads a trusted, unmodified text DXF from splan2dxf (AC1024, mm, up to 8 MiB). From the repository root, choose an unused output name. The script creates a new FreeCAD document in a temporary profile. It never edits the DXF or replaces the target. This tool runs separately from the browser and Windows releases.

**Эксперимент для Debian 13 и FreeCAD 1.0.0.** [Локальный импорт](splan_freecad.py) принимает исходный текстовый DXF из splan2dxf (AC1024, мм, до 8 МиБ). Используйте свой экспорт без правок в других САПР. Из корня репозитория укажите свободное имя для нового документа. Скрипт работает во временном профиле, сохраняет исходный DXF и отказывается заменять существующий файл. Это отдельный инструмент для Linux.

```sh
/usr/bin/python3 -I verification/splan_freecad.py examples/indicator.dxf indicator.FCStd
/usr/bin/python3 -I verification/test_splan_freecad.py examples
```

The second command creates and reopens both examples. With the standard importer the A4 sheet had 60 of 66 expected label directions, no matching junction faces and no matching arrowhead faces. With the helper, the reopened documents matched these reference measurements.

Вторая команда создаёт и заново открывает оба примера. При обычном импорте А4 совпали углы 60 из 66 надписей. Совпадающих граней точек и наконечников не нашли. После дополнительной обработки и повторного открытия документов проверка дала следующие результаты.

| DXF | mm | Text and angle / Текст и угол | Junctions / Узлы | Arrowheads / Стрелки | Polygon fills / Заливки многоугольников |
| --- | ---: | ---: | ---: | ---: | ---: |
| demo | 34 | 8/8 | — | 2/2 | 2/2 |
| indicator | 102 | 66/66 | 4/4 | 6/6 | — |

The script checks text and anchor positions before correcting the known degrees/radians mismatch. It builds marker faces and simple polygon fills from the converter’s tagged entities. It rejects ambiguous labels, splines, images, masks and mirrored text. Hidden items are skipped with a warning. Groups, layouts and electrical connectivity are not transferred. This is a geometry check without rendering. Compare line styles, colour, label spacing and printed output before use.

Скрипт сверяет текст и координаты привязки, затем исправляет поворот только при подтверждённой путанице градусов и радиан. Из объектов с метками конвертера строит грани узлов, стрелок и простых многоугольных заливок. При неоднозначных надписях, сплайнах, картинках, масках или зеркальном тексте останавливается. Скрытые элементы пропускает с предупреждением. Группы, компоновки и электрические связи не переносит. Проверялась геометрия без отрисовки. Перед использованием сверьте типы линий, цвета, интервалы надписей и печать.

### One numeric correction · Правка одного номинала

**Beta, Debian 13, FreeCAD 1.0.0.** In our A4 test the FreeCAD C++ path `Import.writeDXFObject(doc.Objects, path, 14, False)` produced identical files before and after changing R1. Both contained zero TEXT entities. [This helper](freecad_text.py) copies the original splan2dxf DXF and changes one TEXT value. Use a fresh folder and a trusted export. Edit only `job/edit.FCStd`, save it, then close FreeCAD. Keep the other files in `job` unchanged.

**Бета для Debian 13 и FreeCAD 1.0.0.** В опыте с А4 экспорт через `Import.writeDXFObject` до и после замены номинала дал одинаковые файлы. Исчезли все 66 надписей. [Скрипт](freecad_text.py) переносит правку в копию исходного DXF. Возьмите свой экспорт из splan2dxf и свободное имя папки.

```sh
/usr/bin/python3 -I verification/freecad_text.py start examples/indicator.dxf job
```

In `job/edit.FCStd`, set the upper resistor's **Text** property to `470` and save. The other two labels should still read `330`.

Откройте только `job/edit.FCStd`. У верхнего резистора R1 замените `330` на `470` в свойстве **Text**. Сохраните FCStd и закройте FreeCAD. Оставьте остальные файлы в папке без изменений.

```sh
/usr/bin/python3 -I verification/freecad_text.py apply job result.dxf
```

Use one unambiguous label on `SP_TEXT` or `SP_VALUE`. Keep the digit count (1–16) and any unit suffix, e.g. `330 Ω` → `470 Ω`. Check text spacing and update the parts list and sPlan project separately. An unchanged drawing yields an exact copy. Existing output files are never overwritten.

Допускается одна надпись на слое `SP_TEXT` или `SP_VALUE` с однозначным положением. Сохраните число цифр (1–16) и единицу измерения, например `330 Ω` → `470 Ω`. Проверьте ширину надписи, отдельно поправьте перечень элементов и проект sPlan. Без правок получится побайтная копия DXF. Скрипт откажется перезаписывать файл.

[Local regression test / Локальная проверка](test_freecad_text.py)

```sh
/usr/bin/python3 -I verification/test_freecad_text.py examples
```

## A4 · QElectroTech

With ezdxf installed, pass the directory containing `splan8.py` and `splan_analysis.py` from [QElectroTech, revision 53014f4][qet]. The test reads [indicator.spl8](../examples/indicator.spl8) with QET and checks the matching DXF for geometry, lineweights, labels and groups. The tolerance is 0.00001 mm. The eight nets with terminals are checked in the source schematic only.

Установите ezdxf и укажите каталог с модулями `splan8.py` и `splan_analysis.py` из [QElectroTech, ревизия 53014f4][qet]. Тест читает [indicator.spl8](../examples/indicator.spl8) через QET и сверяет геометрию, толщины линий, надписи и группы с DXF. Допуск составляет 0,00001 мм. Восемь цепей с выводами проверяются только в исходной схеме.

```sh
python verification/qet.py ../qelectrotech-source-mirror/tools/splan_import
```

[qet]: https://github.com/qelectrotech/qelectrotech-source-mirror/tree/53014f48c6d0643aa807f856b0c6da5eadcc5363/tools/splan_import

## A4 layout / Оформление А4

The [paper example](../examples/README.md#english) has its own regression checks. Native builds check fresh DXF output. Before publishing, we check the saved DXF, the saved PDF and a new print from the offline viewer. The limits for endpoint positions are 0.000001 mm in DXF and 0.2 mm in PDF. The DXF test also checks the individual heights of the two document codes. At 50 pixels/mm we sample the top border, the wire leading to R1 and the first row divider in the rendered PDF. The comparison allows two pixels of rounding. These thresholds apply to the test files only.

В [учебном примере](../examples/README.md#русский) сравниваем координаты концов линий с порогом 0,000001 мм в DXF и 0,2 мм в PDF. Высоты текста в DXF восстановлены из координат SPL8 с одинарной точностью, порог для них 0,00001 мм. Отдельно проверяем высоту обозначения документа в графах 2 и 26. В PDF при 50 пикселях на миллиметр измеряем толщину верхней рамки, провода к R1 и разделителя после первой строки перечня. На округление отводим два пикселя. Это настройки теста. Применять их как допуски ГОСТ нельзя.

```sh
python verification/test_eskd.py -v
python site/build.py
python verification/indicator.py
python verification/lab.py
```

## Browser

### Frame overlay / Проверка рамки

After building the site, run `node verification/frame_geometry.mjs` for the numeric checks. The same tests run inside `node site/smoke.mjs`. In `python verification/viewer.py`, a synthetic A3 drawing has a 10 mm break at the top. The test zooms to the gap, checks the next sheet against Form 2a and excludes landscape A4 and custom sizes. A real conversion of the [A4 example](../examples/indicator.spl8) must preserve SVG bytes and rendered PDF pixels with the overlay on.

После сборки сайта `node verification/frame_geometry.mjs` проверяет размеры А0–А4, стыки отрезков, перекрытия и пропуски. Команда `python verification/viewer.py` открывает лист А3 с разрывом 10 мм и проверяет переход к нему. В [образце А4](../examples/indicator.spl8) горизонталь формы 1 совпадает с верхней стороной формы 2а. При выборе формы 2а просмотрщик должен заметить, что у графы 2 справа нет линии длиной 15 мм. Повторный замер после подгонки под А4 с полями 5 мм должен показать 102 мм на схеме и около 97,14 мм на бумаге.

### Ruler / Линейка

Before deployment, Chromium opens the [A4 drawing](../examples/indicator.spl8) and records the screen positions of XT1 and XT2. The test taps or clicks those positions, checks that neither terminal moves by a pixel and expects 102 mm. It compares the rendered PDF before and after measuring and searches the PDF for `Светодиод красный`.

Перед публикацией сайта Chromium запоминает положение XT1 и XT2 на экране и нажимает на обе точки по исходным координатам. Сдвиг на пиксель и более считается ошибкой. Линейка должна показать 102 мм. Тест сравнивает изображение страницы PDF до и после замера и находит в PDF текст «Светодиод красный».

### Downloads / Выгрузки

The [Pages build](../.github/workflows/pages.yml) checks the Excel page and the standalone HTML. The [Windows build](../.github/workflows/ci.yml) checks the viewer extracted from its ZIP. A failure stops that publication. Chromium opens `variants.spl8` at 390 px and selects sheets 3 and 1. The R1 filter must show 680 Ω then 330 Ω. The workbook must keep all six records. ezdxf checks the two drawings in order, including their labels. Both runs check grouped R1 and R2, a literal label containing a comma and two nested R5 components drawn in reverse order. The full browser test covers a 25-part group and also distinguishes R1 from R10 and R11, skips a matching caption and checks keyboard focus, scrolling and the downloaded SVG.

Перед публикацией сайта проверяются страница Excel и автономный HTML. В Windows проверяется просмотрщик из собранного ZIP. Сбой останавливает соответствующую публикацию. В Chromium при ширине 390 пикселей выбираем листы 3 и 1 в примере `variants.spl8`. Поиск R1 должен показать 680 и 330 Ом. В XLSX должны остаться все шесть записей. С помощью ezdxf проверяем порядок и надписи в двух чертежах. Оба прогона проверяют группу R1 и R2, одиночную надпись с запятой и вложенные R5 в обратном порядке. Полный тест проверяет группу из 25 элементов и отличает R1 от R10 и R11, пропускает постороннюю надпись и проверяет возврат фокуса, прокрутку и скачанный SVG.

With Chromium already installed, set `CHROMIUM` to its path and skip the installation. Если Chromium уже установлен, укажите путь к нему в переменной `CHROMIUM` и пропустите установку браузера.

```sh
python -m pip install -r verification/browser.txt
python -m pip install --only-binary=:all: -r verification/requirements-pdf.txt
python -m playwright install --only-shell chromium
python site/build.py
python verification/viewer.py
python verification/compare.py
python verification/sharing.py
python verification/lab.py
python verification/listing.py --runs 1
python verification/xlsx.py --downloads build/pages
```

After [extracting the Windows package](../docs/BUILD.md#english) / После [распаковки архива Windows](../docs/BUILD.md#русский)

```sh
python verification/xlsx.py --downloads build/SPlanViewer.html
```

### Firefox and WebKit

The [weekly check](../.github/workflows/browsers.yml) uses a 320 px viewport in each engine on Linux. It finds a Cyrillic label on A4, searches across sheets and reads the DXF archive for sheets 3 and 1. To repeat it locally, run the following from the repository root.

[Еженедельная проверка](../.github/workflows/browsers.yml) в Linux охватывает поиск по кириллице на А4, переход между листами и проверку скачанного ZIP с двумя DXF при ширине окна 320 пикселей. Для [проверки Safari на iPhone или iPad](https://github.com/OopsSec/splan2dxf/issues/13) нужен отдельный отзыв.

```sh
python -m pip install -r verification/browser.txt
python -m playwright install --with-deps firefox webkit
python site/build.py
python verification/cross_browser.py firefox
python verification/cross_browser.py webkit
```

### Excel startup / Открытие перечня

`python verification/listing.py --runs 5` measures the median time from file selection to a visible table with an enabled XLSX button after one warm-up per size. Each generated sheet has eight resistors and 24 wires. The test checks one initial worker request, no drawing or preview, and workbook rows in the selected order. Elapsed time is informational. Pass a previous site directory and `--baseline` to measure the older two-worker path.

Тест открывает 1, 10 и 100 листов по восемь резисторов и 24 линии на каждом. После прогрева измеряет время от выбора файла до появления строк и доступной кнопки XLSX. Результат проверки зависит от числа запросов и содержимого выгрузки. Время приводится для сравнения. Для старой сборки передайте каталог сайта и `--baseline`.

For the empty list check, open a sheet containing a free text label R3. Search for R3 on the drawing. In a project with a stored part R1 on another sheet, select all sheets from the empty list and export. Only R1 should appear. An empty search result in a populated list must keep its filter controls.

Для проверки пустого перечня откройте лист со свободной надписью R3 и найдите её через «Искать на схеме». Если на другом листе есть компонент R1, выберите все листы из пустого перечня и выполните экспорт. В нём должен быть только R1. При отсутствии совпадений в заполненном перечне должны остаться кнопки фильтра.

### Additional checks / Дополнительные проверки

```sh
python verification/layout.py
python verification/workspace.py
python verification/xlsx.py
python verification/dxf_ui.py
python verification/offline_check.py build/pages/DXFCheck.html
python verification/indicator.py
python verification/printing.py
python verification/folder.py
```

The workspace check runs offline at 320, 390 and 1366 px. It checks zoom, keyboard navigation, the ruler and print range validation. Pass a path to test a standalone HTML build.

Для проверки автономной сборки передайте путь к HTML-файлу в `verification/workspace.py`. Тест сверяет положение чертежа при смене масштаба, работу клавиш, линейки и выбор листов для печати.

The XLSX check opens the site and the offline viewer in all three languages. It checks sheet order, duplicate references, hidden values and literal text. A row with three warnings must count once. Searching for DNP under duplicate references leaves one visible row and all six records in both XLSX and CSV. Switching sheets clears the filter even if the same warning appears on both sheets.

Тест XLSX открывает сайт и автономный просмотрщик на трёх языках. Он проверяет порядок листов, повторные обозначения, скрытые значения и текстовые поля. Строка с тремя замечаниями должна учитываться один раз. При поиске DNP среди повторов видна одна строка, а в XLSX и CSV остаются все шесть записей. При смене листа фильтр сбрасывается, даже если на обоих листах есть одинаковое замечание.

The comparison and folder checks exercise a single copied HTML file offline. They cover preserving A after an invalid B, object multiplicity, page count, drawing order, code pages, PDF and filtered navigation across result pages. The Node smoke test separately verifies the matcher against WebAssembly output.

Before deployment, Chromium checks conversion warnings for A, B and both files on screen and in the comparison PDF. It also checks section links in the KOMPAS guide across all three languages.

The viewer check serves the generated pages on loopback. It exercises touch and mouse input, measures the demo, checks a clean SVG and PDF, repeats a cross-sheet search on three locales and verifies missing previews and invalid print ranges.

Тесты сравнения и папок открывают копию одного HTML-файла без сети. Они проверяют возврат к A при ошибке в B, совпадающие объекты, число листов, порядок отрисовки, кодировки, PDF и переходы между страницами списка после фильтрации. Тест Node отдельно проверяет сравнение на данных WebAssembly.

Перед публикацией Chromium сверяет предупреждения для A, B и обоих файлов на экране и в PDF сравнения. Также проверяются ссылки на разделы инструкции КОМПАС на трёх языках.

Тест просмотрщика запускает локальный сервер на петлевом интерфейсе. Он проверяет касания и мышь, размер на примере, отсутствие разметки в SVG и PDF, поиск на трёх языках, пропуски предпросмотра и ошибочные диапазоны печати.

## XT1-XT2

Measure the two terminal centres in a local 1:1 vector plot of [indicator.dxf](../examples/indicator.dxf). Use a single unrotated A4 portrait page. These commands use only Python and PyMuPDF. Linux CI checks the saved Chromium PDF and synthetic controls. To check another plot of this drawing, substitute its path.

Проверить расстояние между центрами клемм можно на своём компьютере. Нужен векторный PDF из [indicator.dxf](../examples/indicator.dxf) в масштабе 1:1, одна страница А4 в книжной ориентации без поворота. Достаточно Python и PyMuPDF. В Linux CI проверяются сохранённый PDF из Chromium и синтетические примеры. Для проверки другого вывода этой же схемы замените путь к PDF.

```sh
python -m pip install -r verification/requirements-pdf.txt
python verification/terminal_spacing.py examples/indicator.pdf
python verification/test_terminal_spacing.py
```

The [AutoCAD report](https://github.com/OopsSec/splan2dxf/pull/4#issuecomment-8211926914) describes four cubic segments per circle. Chromium used 32 in the saved example. The script looks for exactly two vertically aligned paths with at least three cubic segments and both dimensions within 0.2 mm of 3 mm. It prints the distance between their box centres. The browser tests use a tighter 0.02 mm size tolerance and check the expected spacing within 0.1 mm at each scale. These tolerances apply only to this fixture.

В [отчёте по AutoCAD](https://github.com/OopsSec/splan2dxf/pull/4#issuecomment-8211926914) у каждой окружности четыре кубических сегмента, в сохранённом примере Chromium их 32. Скрипт ищет ровно два контура на одной вертикали, каждый минимум из трёх кубических сегментов, шириной и высотой 3 ± 0,2 мм. Расстояние измеряется между центрами описывающих прямоугольников. В тестах браузера допуск на размер контура строже, 0,02 мм. Для каждого масштаба расстояние сверяется с расчётом с допуском 0,1 мм. Эти допуски относятся только к данному примеру.

## Interop

Run these optional checks from the repository root with Node 24, Go 1.27.5 and the Python requirements. The three JavaScript libraries are test dependencies only. Neither the converter nor the web inspector needs npm.

~~~sh
go build -buildvcs=false -trimpath -o build/splan2dxf .
python -m pip install -r verification/requirements.txt
npm install --prefix build/interop --ignore-scripts --no-audit --no-fund autocad-dxf@1.5.0 dxf-parser@1.1.2 dxf@5.3.1
node verification/interop.mjs
python verification/interop.py ./build/splan2dxf
~~~

The Node check uses the published demo by default. The Python check creates fresh DXFs for the demo and all 24 synthetic sheets in a temporary directory, runs ezdxf audit and passes the reference records to Node. Compare [the expected omissions for these versions](../docs/DXF-TOOLS.md#checks) before changing an assertion. The JSCAD and floor plan prototype experiments are separate manual checks.

After `python site/build.py`, run `python verification/pages.py` for static site checks and `python verification/dxf_ui.py` for the browser inspector. The latter uses the same Playwright and Chromium setup as the viewer. Test inputs remain local.

Для проверки совместимости на примере достаточно команды Node после установки тестовых модулей. Скрипт Python заново создаёт DXF для примера и 24 листов, выполняет аудит ezdxf и сверяет записи в трёх модулях JavaScript. В рабочие версии утилиты и сайта эти зависимости не входят.
