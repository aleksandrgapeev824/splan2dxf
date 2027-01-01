# sPlan 7 · SPLAN70

[English](#english) · [Русский](#русский) · [Test set / Выборка](#sources)

## English

**Beta since v1.5.0.** Drop one `.spl7` into [the viewer](https://oopssec.github.io/splan2dxf/spl8-viewer/) or the offline `SPlanViewer.html`. For batches, the Windows app accepts folders containing both `.spl7` and `.spl8`. A failed input does not cancel the other projects. The original EXE name is unchanged so existing shortcuts still work.

**Text.** These drawings use single-byte strings. The reader picks one encoding per project. It checks for bytes unique to one supported encoding, then looks for runs of three likely Cyrillic letters. An internal letter like **і** in **Вхід** counts in this run. Sheet names can help with short labels. Hidden text can break a tie when everything visible is ASCII.

A number followed by a short Cyrillic unit at the end of a visible label or before `±` or `/`, as in `50 В ±5%`, `10 мА` or `100 Ом`, can indicate Windows-1251. Accented Western words in the labels or sheet names take precedence over this hint. A single `А` is ambiguous. The bytes for `2 А` in Windows-1251 also read as `2 À` in Windows-1252. Check a known word, the sheet name and a component value. If the result is wrong, select the encoding in the viewer to regenerate the DXF or use the desktop command below. Other code pages and mixed encodings are unsupported.

```bat
SPlan8ToDXF.exe --encoding 1251 "Cyrillic.spl7"
SPlan8ToDXF.exe --encoding 1252 "Western.spl7"
SPlan8ToDXF.exe --encoding auto --zip "Drawings"
```

**Geometry.** The [reader](../internal/converter/legacy7.go) handles observed layouts of types 1–12. Short text fields have a 32-bit byte count and a repeated single-byte length. Sheet names use at most 30 bytes. A junction disk uses 1.2 mm plus the pen width when outlined. The DXF application ID `SPLAN8` stays the same for consumers of source offsets and object types in XDATA. Use the original header to identify the format.

Check line ends, arcs, masks, fonts and junctions against the original before production use. Unknown types, invalid lengths, unsupported images or an unreadable later sheet stop export of that project. Keep the diagnostic and the offset for a [bug report](../SUPPORT.md#english). For an older `.spl` or unsupported file, try saving a separate copy from sPlan 8. Renaming the file does not change its structure.

## Русский

**Бета-версия с 1.5.0.** Перетащите один `.spl7` в [просмотрщик](https://oopssec.github.io/splan2dxf/ru/otkryt-spl8/) или откройте автономный `SPlanViewer.html`. Для массовой конвертации в Windows можно перетащить на EXE папку, где лежат и `.spl7`, и `.spl8`. Ошибка в одном проекте не остановит остальные. Имя EXE сохранено для совместимости с ярлыками.

**Кодировка.** Строки в этих файлах однобайтовые. Программа выбирает одну кодировку на проект. Сначала ищет байты, допустимые лишь в одной из двух кодировок, затем последовательности из трёх предполагаемых кириллических букв. Учитываются и буквы внутри слова, например **і** в украинском **Вхід**. При коротких надписях помогает имя листа. Если весь видимый текст состоит из ASCII, учитываются скрытые подписи.

Число с единицей измерения в конце видимой подписи или перед знаком `±` либо `/`, например `50 В ±5%`, `10 мА` или `100 Ом`, может указывать на Windows-1251. Западные слова с диакритикой в надписях или названиях листов важнее этой подсказки. Одиночная буква `А` неоднозначна. Строки `2 А` в Windows-1251 и `2 À` в Windows-1252 записаны одинаковыми байтами. Сверьте знакомое слово, название листа и номинал. Если текст искажён, укажите кодировку в просмотрщике для повторного экспорта DXF или в командной строке. Другие кодовые страницы и сочетания разных кодировок не поддерживаются.

```bat
SPlan8ToDXF.exe --encoding 1251 "Плата.spl7"
SPlan8ToDXF.exe --encoding 1252 "Größe.spl7"
SPlan8ToDXF.exe --encoding auto --zip "Проекты"
```

**Геометрия.** [Модуль импорта](../internal/converter/legacy7.go) читает изученные варианты записей типов 1–12. Короткие строки содержат длину в четырёх байтах и её однобайтовый повтор. В имени листа допускается до 30 байт. Диаметр узла составляет 1,2 мм, при видимой обводке добавляется ширина линии. В XDATA чертежа сохранено имя приложения `SPLAN8` для совместимости со скриптами, читающими адреса и типы объектов. Версию определяйте по заголовку исходника.

До печати сверьте окончания линий, дуги, маски, шрифты и узлы с оригиналом. При неизвестном типе записи, неверной длине, неподдерживаемой картинке или ошибке чтения следующего листа экспорт проекта прекращается. Сохраните текст ошибки и позицию в файле для [сообщения об ошибке](../SUPPORT.md#русский). Для старого `.spl` или неподдерживаемого файла попробуйте сохранить отдельную копию из sPlan 8. Переименование файла не меняет его структуру.

<a id="sources"></a>

## v1.5.0 · Test set / Выборка

| Check / Проверка | Result / Результат |
| --- | ---: |
| Distinct SPL7 inputs / Разных исходников SPL7 | 81 |
| Sheets in desktop DXF / Листов в DXF настольной версии | 181 |
| DXF model space objects / Объектов в пространстве модели | 231 001 |
| TEXT · GROUP · IMAGE | 51 895 · 29 167 · 13 |
| ezdxf audit errors / fixes · Ошибок / исправлений | 0 / 0 |
| Matching DXF ENTITIES sections, offline viewer vs CLI / Совпадений ENTITIES у автономного просмотрщика и CLI | 181 / 181 |
| Pages printed to PDF in offline Chromium / Страниц PDF из автономного Chromium | 181 |
| Automatic selection 1251 / 1252 · Выбор кодировки 1251 / 1252 | 74 / 7 |

Both exports share a Go reader. Byte comparisons test consistency. For an independent spot check, we opened 11 originals in ABACOM Viewer under Wine 10 and checked selected sizes and labels. PDF counts check pagination. There was no exhaustive visual comparison or AutoCAD acceptance test. The sample is skewed, with 65 files from two Karat repositories by one author.

Обе версии используют один модуль чтения на Go, поэтому побайтовое сравнение проверяет согласованность результатов. Для независимого контроля открыли 11 оригиналов в ABACOM Viewer под Wine 10 и выборочно сверили размеры и надписи. В PDF проверили число страниц. Сплошного визуального сравнения и приёмки в AutoCAD не было. Выборка неоднородна, 65 файлов относятся к двум проектам Karat одного автора.

[Reader tests / Тесты чтения](../internal/converter/legacy7_test.go) · [Offline test / Проверка без сети](../verification/viewer.py) · [Reproduction / Запуск](../verification/README.md#browser)

| Source at tested revision / Источник на момент проверки | SPL7 |
| --- | ---: |
| [Fmulder007/Karat-3.5](https://github.com/Fmulder007/Karat-3.5/tree/4bd54170f13627e8ad87b848d1cebaaef7344268) | 35 |
| [Fmulder007/Karat-3FM](https://github.com/Fmulder007/Karat-3FM/tree/17f0b2bcda1eecf4d300aa5e3cf902c377992484) | 30 |
| [MPS-CW-2024/SkvorstovNP.71](https://github.com/MPS-CW-2024/SkvorstovNP.71/tree/f50d5003e3faf2595b33c134bc7f53688e5a1407) | 3 |
| [MPS-CW-2024/TarasovaMA.71](https://github.com/MPS-CW-2024/TarasovaMA.71/tree/01928796a543f9e7303fd69dd1310f36c23ea9ac) | 3 |
| [ru0aog/RP2040_beacon](https://github.com/ru0aog/RP2040_beacon/tree/5771ca428c83d23c51177e29b9ae3fb63c91de25) | 2 |
| [serj93/avr-remote-control-system](https://github.com/serj93/avr-remote-control-system/tree/481062465f66d937e6b5182888462ac2019a9ac8) | 2 |
| [DonBoxGit/Clock_Alarm](https://github.com/DonBoxGit/Clock_Alarm/tree/362cf626be327c5cdfd1fdfa2af5847282a90cb2) | 1 |
| [Ni3nayka/TANK](https://github.com/Ni3nayka/TANK/tree/89371395c0dd31ad9388ebe5ccc75f65c125aadf) | 1 |
| [aaa055/GreenhouseProject](https://github.com/aaa055/GreenhouseProject/tree/5b5e6b5e855d63d5f9e6a30b3b2f3d1db2add411) | 1 |
| [kvic68/PAC-RK](https://github.com/kvic68/PAC-RK/tree/5b13091b89edf2d2a59e521a016420b0451f5a80) | 1 |
| [maestro-102/electronic_load](https://github.com/maestro-102/electronic_load/tree/87728a7eb38c90e7cf884aef23df0cab0e1a0cb1) | 1 |
| [tysch/STM32-Nixie](https://github.com/tysch/STM32-Nixie/tree/d7e22743992af972b278b0419c699cd3a67c4ee7) | 1 |
