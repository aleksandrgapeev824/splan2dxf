# From sPlan to CAD · Перенос схем в САПР

[English](#english) · [Русский](#русский) · [Reproduce / Повторить](#tests) · [Sources / Исходники](#code) · [Roadmap / План](ROADMAP.md)

## English

**1 January 2027.** The question is whether an engineer can open a sheet, change one component, save and reopen it without losing anything else. These are targeted observations about [this build][build]. The synthetic cases exercise specific layouts. They cannot estimate success on arbitrary user drawings.

**Local comparison.** Run the [probes](../verification/transfer_probes.py) and compare `inventoryChanged` with `content`. On A4, counts stay constant across all nine edits. The [checker](../site/inspect.mjs) matches 162 of 162 entities after a clean ezdxf save, including the four round SP_DOT hatches. Each edit changes one pair. In addition to the four edits below, try moving a wire corner by 0.4 mm or a SOLID vertex by 0.5 mm, closing a wire, shifting a junction by 1 mm or reducing its radius from 0.75 to 0.5 mm. Reordering the two arcs without XDATA gives no change. A triangle on the same layer is skipped and the original dot has no match. Different units stop coordinate comparison.

**Same text, different font.** Convert [demo.spl8](../examples/demo.spl8) twice, with the default settings and with the LibreCAD profile. Compare the two DXFs. All eight TEXT objects change style names, but only five lose the bold flag and switch from arialbd.ttf to arial.ttf. The other three already use arial.ttf. On two copies written by GDAL 3.10.3, three names changed while five MTEXT labels lost bold under an unchanged name. These numbers overlap and must be read separately. Compare the screen and the PDF in the target CAD program. In particular, check Ключ and 330 Ω.

**Check the scale before changing units.** Compare a drawing with its saved copy. Changing $INSUNITS from mm to inches without changing the numbers can turn 34 mm into 863.6 mm on import. If the coordinates were divided by 25.4 as well, the physical length can be correct. In FreeCAD 1.0.0 we measured both outcomes after a save and reopen. For a copy with $INSUNITS absent or zero, even $MEASUREMENT = 0 instead of 1 changed the import size in that version. Open a fresh copy and measure the same two terminals in both files. Check the source units in the import dialog before applying any scale factor.

DXF Check looks for a common ratio in the sorted lengths and XY spans of at least three straight segments of differing lengths (LINE or open two-vertex LWPOLYLINE). It checks mm, cm, m, km, inches and feet. A matching pattern says nothing about blocks, curves or the whole sheet. The checker never rescales the drawing. Different, missing, conflicting or unknown insertion units prevent matching individual objects.

**A font can change inside MTEXT.** Compare `{\fArial|b0|i0;R1}` with `{\fCalibri|i0|b0;R1}` at the same point in two millimetre drawings. Expect one changed font request and no text edit. A whole-label command can override the STYLE table. A mixed label such as `{\fArial;R}{\fCalibri;1}` is reported as unresolved. Without matching units, check the counts by font only. The checker does not detect a fallback selected by the operating system.

**Same label count, different letters.** Open the original and the saved copy in DXF Check. For DXF R2007 and newer, check for invalid UTF-8. For R12–2004 the checker can read short TEXT and MTEXT fields using an explicit ANSI_1251 or ANSI_1252 header. If non-ASCII bytes also form valid UTF-8, the checker flags the ambiguity even without units and skips the label in position comparisons. For example, D0 A8 reads as Ш in UTF-8 and РЁ in Windows-1251. A wrong header can still produce wrong letters. Check the local preview against a known label, then reopen the original with the correct encoding before saving another copy.

**Fewer labels after saving?** Search for one missing identifier, select the object in CAD and compare that area with the original PDF. Eight labels can become zero both when the writer drops the text and when it converts all eight to outlines. Also check blocks. Keep the original DXF until you can edit and print the copy.

**Why does search miss Ключ?** In the checker, try the built-in pair. Both drawings contain a 34 mm line and one MTEXT label. The first letter changes from Cyrillic К (U+041A) to Latin K (U+004B). Counts stay the same. For your own drawing, paste the label from the CAD text editor into search and check the original before renaming anything.

**Two fills in demo.dxf.** Move the resistor fill vertex from (74, 58) to (75, 58) mm, leaving the outline intact. In a fresh copy, move the triangle vertex from (127, 31) to (127.3, 31.4) mm. The [browser and offline tests](../verification/dxf_changes.py) expect 26 pairs each time and one change of 1 mm or 0.5 mm respectively. Reversing the boundary gives no change. Adding a hole leaves the original fill unmatched and the copy outside the check. Verify colour in CAD.

**Check in CAD.** For an independent check of copies B, J and K below, record [COMPAREHATCH][ac-hatch] in AutoCAD 2026. Its initial value of 0 omits hatches from drawing comparison. Repeat with 1. In [KOMPAS-3D v24][km-hatch], test original and optimised hatch boundaries in separate imports. Save, reopen and check the centre and radius at (55, 255) mm as well as the other three dots. These are test instructions. Desktop results are still needed.

### What should change first

1. **Check what came back from CAD.** On A4 the [inventory][inventory] noticed a change from mm to inches. Four independent edits left all counts and type details intact. We changed one 330 to 470, replaced Latin XT in XT1 with Cyrillic ХТ, moved the lower terminal 1 mm and shortened one wire by 0.3 mm. The two drawings still have 162 model entities, 66 texts and 11 groups in each test. Keep this quick check, then offer a separate comparison with highlighted differences. An edit may be intentional.
2. **Read dimensions before promising complete import.** A synthetic 37 mm dimension of type 14, placed between a line and a label, stopped export at byte 0x8E. On sheet 2 it also blocked a request for just sheet 1 and its list. Both readers accept types 1–12. The SPL8 layout is a hypothesis based on [OpenLoch][dimension]. For SPL7 we inspected the [linear case][viewer] in another reader. Test each version with its own pair of original saves, plus reference prints. The official [sPlan 8 manual][manual] describes the tools, not their file layout.
3. **Show where line decoration changed.** All 16 public [SPL8 research fixtures][fixtures] produced a DXF that ezdxf could audit without fixes or errors. Three produced style warnings. In a separate synthetic set, every decorated wire had the same ENTITIES section as its control (8/8) and a warning. Test the line and polyline separately for lengthwise and crosswise stripes, both stripes and a coloured dash gap. Keep a single selectable wire. If decoration has to be omitted, point to the object.
4. **Explain a short or empty parts list.** The A4 example has 11 graphic groups and zero stored component records. [QElectroTech][groups] proposed 11 labels with 11 questions. On demo it proposed three with three questions. On variants both paths found nine parts. Keep inferred items separate, require confirmation and test ambiguous tags such as A4, Latin XT1 and Cyrillic ХТ1. In a second probe two relays K8 and K9 both read 24 В. Changing an extra field of K9 left both CSV and XLSX unchanged. The [current summary][counts] counts records. [OpenLoch][parts] considers four extra fields when merging. A purchasing list needs a separate, explicit decision.

### What to keep

- **Page boundaries.** On the seven [layout probes][metadata] our preview returned all ten sheets. The [QET reader][footer] returned the expected count in four projects, raised FormatError in two with variables and returned one sheet instead of two for a long description. In five additional two-sheet cases with 247–251 ASCII characters, both readers saw two sheets through 248. At 249 the footer reaches 600 bytes, outside that reader’s search window. Our preview still returned both sheets for all five. Compare this with the [fixed candidate lengths][lengths] in Native CAD Viewer. No runtime comparison with that viewer was performed.
- **Dimensions on paper and connectivity are separate checks.** Twelve generated T and X cases preserved endpoint offsets within 0.000001 mm and the junction marker count in DXF. At a 0.3 mm gap the [QET analyser][nets] inferred one net without a question, at 0.4 mm it returned two. At 0.4–1.5 mm overshoot the tested points returned one net with a question. An X with and without a dot returned one and two nets respectively. We tested two Python modules, without producing a QET project. Our drawing export makes no claim about electrical connections.
- **Searchable output.** Keep the [reference PDF](../examples/indicator.pdf) searchable and test Cyrillic, actual paper size and terminal spacing. The [other PDF path][png] embeds a PNG. [ABACOM Viewer][abacom] is a useful visual reference. [PCBX][pcbx] advertises several EDA exports. We did not test their fidelity or inspect an implementation of that service.

**Open questions.** Changing only a putative text direction flag, a rectangle corner variant or the scale/unit pair produced identical preview SVG and identical DXF ENTITIES within each pair. Verify with an actual save and a print before changing interpretation. The intentionally rotated upper A4 identifier has its own geometric test. Never rotate all labels as a workaround.

## Русский

**1 января 2027 года.** Главный вопрос для инженера — можно ли открыть лист, поправить один элемент, сохранить и получить обратно все остальные детали без изменений. Здесь описаны отдельные проверки [этой сборки][build]. Искусственные примеры не позволяют оценить долю успешных переносов на произвольных проектах.

**Локальное сравнение.** Запустите [тест](../verification/transfer_probes.py) и сравните `inventoryChanged` с `content`. Во всех девяти опытах с правкой счётчики А4 остаются прежними. После пересохранения в ezdxf без правок [проверка](../site/inspect.mjs) сопоставляет 162 из 162 объектов, включая четыре круглые заливки SP_DOT. Каждая правка меняет одну пару. В дополнение к четырём правкам ниже попробуйте сдвинуть угол провода на 0,4 мм или вершину SOLID на 0,5 мм, замкнуть провод, сдвинуть точку соединения на 1 мм или уменьшить её радиус с 0,75 до 0,5 мм. Перестановка двух дуг без XDATA отличий не даёт. Треугольник на том же слое пропускается, а исходная точка остаётся без пары. При разных единицах координаты не сравниваются.

**Тот же текст, другой шрифт.** Дважды преобразуйте [demo.spl8](../examples/demo.spl8) с обычными настройками и с профилем LibreCAD. Сравните полученные DXF. Во всех восьми TEXT меняется имя стиля. У пяти при этом arialbd.ttf сменяется на arial.ttf и снимается признак полужирного начертания. У остальных трёх arial.ttf был изначально. После записи обоих вариантов через GDAL 3.10.3 меняются три имени, а у пяти MTEXT пропадает полужирное начертание при прежнем имени. Эти счётчики нельзя складывать. Сравните «Ключ» и «330 Ω» на экране и при печати в PDF из вашей САПР.

**Проверьте масштаб до смены единиц.** Сравните чертёж с пересохранённой копией. При смене $INSUNITS с миллиметров на дюймы без пересчёта чисел 34 мм после импорта могут превратиться в 863,6 мм. Если координаты тоже разделили на 25,4, физический размер может быть верным. В FreeCAD 1.0.0 мы измерили оба результата после сохранения и повторного открытия. При нулевом или отсутствующем $INSUNITS даже смена $MEASUREMENT с 1 на 0 повлияла на размер в этой версии. Измерьте расстояние между теми же клеммами в исходнике и копии. Сначала проверьте единицы исходника в настройках импорта.

Проверка ищет общий коэффициент для набора длин и габаритов по X и Y. Нужны хотя бы три прямых отрезка разной длины (LINE или открытые LWPOLYLINE из двух вершин). Поддерживаются мм, см, м, км, дюймы и футы. Вывод относится только к этим отрезкам. Блоки и кривые проверьте отдельно. Программа не масштабирует чертёж. Если единицы различаются, противоречат друг другу, неизвестны или отсутствуют, сопоставление отдельных объектов отключено.

**Шрифт меняется и внутри MTEXT.** Сравните `{\fArial|b0|i0;R1}` и `{\fCalibri|i0|b0;R1}` в одной точке двух чертежей в миллиметрах. Изменится одна команда шрифта, сам текст останется прежним. Такая команда может перекрывать таблицу STYLE. Если в строке два шрифта, как в `{\fArial;R}{\fCalibri;1}`, проверка отметит пропуск. При неизвестных или разных единицах сравните только количество надписей по шрифтам. Какой шрифт фактически выбрала система, по DXF определить нельзя.

**Количество надписей совпало, буквы изменились.** Откройте исходник и копию в проверке DXF. Для DXF 2007 и новее проверьте предупреждения об ошибках UTF-8. Для R12–2004 проверка читает короткие поля TEXT и MTEXT по заголовку ANSI_1251 или ANSI_1252. Если байты с символами вне ASCII подходят и для UTF-8, появится предупреждение даже без единиц чертежа. Такая надпись пропускается при сравнении по координатам. Например, D0 A8 означает «Ш» в UTF-8 и «РЁ» в Windows-1251. Заголовок тоже бывает ошибочным. Сверьте показанный пример с известной надписью, затем откройте исходник в нужной кодировке и сохраните новую копию.

**После сохранения надписей стало меньше?** Найдите обозначение через поиск, выделите объект в САПР и сравните этот участок с исходным PDF. Счётчик покажет 8 → 0 и при удалении всех надписей, и при переводе букв в контуры. Проверьте также содержимое блоков. Сохраните оригинал, пока не проверите редактирование и печать копии.

**Почему поиск не находит «Ключ»?** В проверке DXF нажмите «Найти подмену буквы в слове „Ключ“». В обоих файлах по одному отрезку длиной 34 мм и одной надписи MTEXT. В копии кириллическая К (U+041A) заменена латинской K (U+004B). Счётчики совпадают. На своей схеме попробуйте вставить в поиск надпись из текстового редактора САПР и сверьтесь с оригиналом перед заменой.

**Две заливки в demo.dxf.** Перенесите вершину заливки резистора из (74 / 58) в (75 / 58) мм, оставив обводку на месте. В другой копии перенесите вершину треугольника из (127 / 31) в (127,3 / 31,4) мм. [Тест на сайте и без сети](../verification/dxf_changes.py) ожидает каждый раз 26 пар и одну правку на 1 мм или 0,5 мм соответственно. Обратный обход контура отличий не даёт. Если добавить отверстие, исходная заливка останется без пары, а новая попадёт в число непроверенных. Цвет проверьте в САПР.

**Проверка в САПР.** Для копий B, J и K из практикума запишите значение [COMPAREHATCH][ac-hatch] в AutoCAD 2026. При исходном значении 0 сравнение чертежей пропускает штриховки. Повторите со значением 1. В [КОМПАС-3D v24][km-hatch] отдельно проверьте импорт с исходными границами штриховок и с их оптимизацией. Сохраните файл, откройте снова, проверьте центр и радиус точки у (55, 255) мм и три соседние точки. Результатов этих опытов пока нет.

[ac-hatch]: https://help.autodesk.com/view/ACD/2026/ENU/index.html?guid=GUID-BBB5E4A0-B607-4898-9A6B-A65C51551EE5
[km-hatch]: https://help.ascon.ru/KOMPAS/24/ru-RU/chtenie_strelok_razmer_vinosok.html

### Что менять в первую очередь

1. **Сверять чертёж после САПР.** [Счётчик объектов][inventory] различил миллиметры и дюймы. Четыре независимые правки оставили неизменными все счётчики и состав типов. Поочерёдно заменили 330 на 470, латинские XT в XT1 на кириллические ХТ, сдвинули нижнюю клемму на 1 мм и укоротили провод на 0,3 мм. В каждом случае остались 162 объекта модели, 66 надписей и 11 групп. Нужен отдельный режим подсветки отличий. Решение о том, была ли правка намеренной, принимает автор.
2. **Разобрать размеры.** Между линией и контрольной надписью поместили искусственный размер 37 мм типа 14. Экспорт остановился по смещению 0x8E. На втором листе размер заблокировал даже запрос первого листа и его перечня. Оба наших модуля чтения принимают типы 1–12. Разметка SPL8 основана на гипотезе из [OpenLoch][dimension]. Для SPL7 отдельно изучен [линейный размер][viewer]. Для каждой версии нужны парные сохранения в редакторе и эталонные отпечатки. В [руководстве sPlan 8][manual] описано поведение инструмента, структура записи там не приведена.
3. **Показывать, где упростилась линия.** Все 16 [открытых примеров SPL8][fixtures] дали читаемый DXF. Аудит ezdxf прошёл без исправлений и ошибок, в трёх случаях конвертер предупредил об упрощении. Ещё в восьми искусственных парах секция ENTITIES совпала с контрольной и было предупреждение. Для отрезка и ломаной проверены продольная, поперечная, обе полосы и цветной промежуток штриха. Приоритет — одна выбираемая линия и переход по предупреждению к конкретному объекту.
4. **Объяснять пустой перечень.** На учебном А4 есть 11 графических групп и нет записей компонентов. [QElectroTech][groups] предложил 11 обозначений, каждое пометил вопросом. На demo было три предложения с тремя вопросами. На variants оба подхода нашли девять деталей. Показывать догадки отдельно, проверять неоднозначные A4, XT1 и ХТ1. В другой пробе у реле K8 и K9 указано «24 В». При смене дополнительного поля K9 файлы CSV и XLSX остались прежними. [Текущая сводка][counts] считает записи. [OpenLoch][parts] при объединении учитывает ещё четыре поля. Для закупки нужно отдельное подтверждение.

### Что сохранить

- **Границы листов.** На семи [пробах разметки][metadata] у нас доступны 10 из 10 листов. [Модуль чтения QET][footer] вернул ожидаемое число листов в четырёх проектах, дважды выдал FormatError на переменных и пропустил второй лист при длинном описании. В пяти дополнительных проектах с описаниями из 247–251 букв X оба модуля видят два листа до 248 включительно. При 249 окончание первого листа занимает ровно 600 байт, за пределами окна поиска QET. У нас по два листа во всех пяти случаях. У Native CAD Viewer [фиксированный набор длин][lengths]. Его поведение изучено по исходникам без запуска.
- **Геометрию и электрические связи проверять отдельно.** В 12 искусственных случаях Т- и Х-пересечений DXF сохранил смещения концов с погрешностью меньше 0,000001 мм и число точек соединения. [Анализатор QET][nets] объединил цепи при зазоре 0,3 мм без вопроса, при 0,4 мм оставил две. При выходе за шину на 0,4, 0,8 и 1,5 мм объединил с предупреждением. На кресте с точкой получилась одна цепь, без точки — две. Проверены модули Python, итоговый проект QET не строился. Наш DXF передаёт графику без вывода о соединениях.
- **Поиск по тексту.** Сверять кириллицу, размер бумаги и расстояние между клеммами в [образце PDF](../examples/indicator.pdf). В [другом варианте экспорта][png] на страницу помещается PNG. Для визуального сравнения пригодится [ABACOM Viewer][abacom]. [PCBX][pcbx] заявляет несколько форматов САПР. Код его импортёра и точность преобразования не проверены.

**Что ещё не доказано.** В трёх парах поочерёдно поменяли предполагаемый флаг ориентации, вариант угла прямоугольника и пару «масштаб и единицы». Внутри каждой пары совпали SVG и секция ENTITIES. До изменений нужны отдельные сохранения и печать из редактора. Поворот верхнего номера на учебном А4 проверяется отдельно. Его менять не нужно.

## Tests

From the root, after the [site build](../site/README.md#english), with Python 3.12, Node 24 and [verification dependencies](../verification/requirements.txt). The JSON is a measurement. A zero exit code means the controls passed. Unsupported dimensions are reported separately.

Из корня проекта после [сборки сайта](../site/README.md#русский) с Python 3.12, Node 24 и [зависимостями](../verification/requirements.txt). В JSON записаны наблюдения. Успешный запуск означает прохождение контрольных проверок. Реакция на неподдерживаемый размер записывается отдельно.

~~~sh
python verification/transfer_probes.py
# Optional local QET checkout / Дополнительно с локальной копией QET
python verification/transfer_probes.py --qet /path/to/qelectrotech/tools/splan_import
~~~

[Input generator](../verification/transfer_probes.py) · [WASM and DXF checks](../verification/transfer_probes.mjs) · [A4 geometry](../verification/qet.py) · [DXF regression](../verification/dxf_regression.py)

The 16 external files are a separate manual check. For each SPL8 under [fixtures][fixtures], use the default browser export, collect warnings and run ezdxf audit on the result. The script generates its own synthetic examples. It neither downloads nor redistributes those files.

16 внешних примеров проверены отдельно. Каждый SPL8 из [fixtures][fixtures] выгружен с настройками браузера по умолчанию, записаны предупреждения и результат аудита ezdxf. Скрипт создаёт свои искусственные данные. Внешние файлы он не загружает и не распространяет.

### Exercise

After the build described above, use a new ZIP filename. The command runs the probes first. It packages the same eleven compatible DXF copies, the offline checker, the reference drawing and its PDF. Share only `student/` with the class and keep `teacher/answers.txt` separately. The two controls preserve the supported geometry. Each of the other nine files has one detected change. The incompatible units case stays in the test suite.

После сборки укажите новое имя архива. Скрипт сначала проверит одиннадцать копий с одинаковыми единицами и соберёт их вместе с автономной проверкой, эталоном и PDF. Студентам выдайте только папку `student/`. Ответы лежат в `teacher/answers.txt`. Две контрольные копии сохраняют проверяемую геометрию, в остальных девяти обнаруживается по одной правке. Пример с другими единицами остаётся в тестах.

~~~sh
python verification/transfer_probes.py --exercise dxf-lab.zip
~~~

**Independent check.** In the extracted `student` folder, run `ogrinfo -ro -al -json -features J.dxf` and repeat for K, B, F and the original. GDAL 3.10.3 returned four SP_DOT polygons in each file. For the top one, the midpoint and half-width of its X range were 56 and 0.75 mm in J, 55 and 0.5 mm in K, 55 and 0.75 mm elsewhere. This works here because these arcs include the left and right extrema as endpoints. A polygon approximation can miss extrema at other angles.

**Независимая проверка.** В распакованной папке `student` выполните `ogrinfo -ro -al -json -features J.dxf`. Повторите для K, B, F и оригинала. GDAL 3.10.3 вернул по четыре многоугольника SP_DOT. У верхнего середина диапазона X и половина его ширины составили 56 и 0,75 мм в J, 55 и 0,5 мм в K, 55 и 0,75 мм в трёх остальных файлах. Здесь концы дуг совпадают с крайними точками по X. При других углах многоугольная аппроксимация может их пропустить.

## Code

| Project | Code paths / Участки кода |
| --- | --- |
| [splan2dxf][build] | [SPL8][spl8] · [SPL7][spl7] · [Extra fields / Доп. поля][extra] · [Wire style / Линии][wire] · [Source identity / Метки источника][identity] |
| OpenLoch | [Dimension][dimension] · [Reading dimension fields][dimensionfields] · [Text orientation][text] · [Corners][corners] · [Scale][scale] · [Parts][parts] |
| QElectroTech | [Page boundary][footer] · [Group candidates][groups] · [Labels][labels] · [Wire rules][nets] |
| Native CAD Viewer | [Terms][terms] · [SPL7 dimension][viewer] · [SPL8 page ends][lengths] · [PDF][png] |
| SPL8 Research | [Colour flags][decorations] · [Tests][decorationtests] · [Samples][fixtures] |

No third-party implementation is included. Use independently generated fixtures and reference saves. / Чужих реализаций в проверках нет. Для подтверждения полей нужны независимо подготовленные данные и эталонные сохранения.

[build]: https://github.com/OopsSec/splan2dxf/actions/runs/53077605717
[manual]: https://www.abacom-online.de/PDF/sPlan80_UK.pdf#page=25
[abacom]: https://www.electronic-software-shop.com/lng/en/support/free-viewer-software/
[pcbx]: https://pcbx.tools/formats/splan
[metadata]: ../verification/metadata.py
[inventory]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/site/inspect.mjs#L11-L42
[counts]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/summary.go#L105-L137
[spl8]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/reader.go#L342-L351
[spl7]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/legacy7.go#L186-L197
[extra]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/reader.go#L321-L326
[wire]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/dxf.go#L706-L709
[identity]: https://github.com/OopsSec/splan2dxf/blob/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded/internal/converter/dxf.go#L194-L207
[dimension]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/records.cpp#L241-L248
[dimensionfields]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L259-L275
[text]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L165-L179
[corners]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L198-L204
[scale]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/formats/splan/splan.cpp#L715-L716
[parts]: https://github.com/denizkoekden/OpenLoch/blob/302b4239e5268c97eb66c2a51151b0284ec4b8af/src/modules/schematic/partslist.cpp#L31-L51
[footer]: https://github.com/qelectrotech/qelectrotech-source-mirror/blob/7af0b32f7dae1864fb4b82e30b664f5afb0f06bd/tools/splan_import/splan8.py#L220-L272
[groups]: https://github.com/qelectrotech/qelectrotech-source-mirror/blob/7af0b32f7dae1864fb4b82e30b664f5afb0f06bd/tools/splan_import/splan_analysis.py#L265-L270
[labels]: https://github.com/qelectrotech/qelectrotech-source-mirror/blob/7af0b32f7dae1864fb4b82e30b664f5afb0f06bd/tools/splan_import/splan_analysis.py#L447-L455
[nets]: https://github.com/qelectrotech/qelectrotech-source-mirror/blob/7af0b32f7dae1864fb4b82e30b664f5afb0f06bd/tools/splan_import/splan_analysis.py#L282-L314
[terms]: https://github.com/jfk-solutions/native-cad-viewer/blob/dc601d5d8e12fc8dc1bd281b2e6f1770aa7d8160/LICENSE#L1-L6
[viewer]: https://github.com/jfk-solutions/native-cad-viewer/blob/dc601d5d8e12fc8dc1bd281b2e6f1770aa7d8160/src/formats/splan-reader.ts#L170-L222
[lengths]: https://github.com/jfk-solutions/native-cad-viewer/blob/dc601d5d8e12fc8dc1bd281b2e6f1770aa7d8160/src/formats/splan-reader.ts#L299-L319
[png]: https://github.com/jfk-solutions/native-cad-viewer/blob/dc601d5d8e12fc8dc1bd281b2e6f1770aa7d8160/src/formats/splan-pdf.ts#L28-L48
[decorations]: https://github.com/alysenko4317/spl8-research/blob/486d787ffda96023d9ce087f9dc613cc7f58a0f2/spl8/reader.py#L61-L98
[decorationtests]: https://github.com/alysenko4317/spl8-research/blob/486d787ffda96023d9ce087f9dc613cc7f58a0f2/tests/test_polyline_decoration.py#L19-L42
[fixtures]: https://github.com/alysenko4317/spl8-research/tree/486d787ffda96023d9ce087f9dc613cc7f58a0f2/fixtures
