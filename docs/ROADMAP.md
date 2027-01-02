# splan2dxf · Roadmap / План развития

[English](#english) · [Русский](#русский) · [Earlier measurements / Архив замеров](#baseline) · [Ideas / Предложения][ideas]

## English

**1 January 2027 · Reliable handoff to CAD.** Start with the same two questions for every target. Did the whole drawing arrive? Can I change one component and reopen the result with everything else intact? See the [test results and code references](TRANSFER.md#english).

| Order | Work | Decision |
| --- | --- | --- |
| Now | 16–19, 10 and 12. Run CAD trials alongside the Windows package checks. Continue 20 with resaves from desktop CAD and request reference drawings for 21. | Record each CAD version and path separately. Never imply a test passed because a package shipped. |
| Next | 20–23. Compare round trips, handle dimension records and identify losses on the actual sheet. | Users can locate differences or see exactly what could not be checked. |
| Then | 24–26. Review components and compare revisions, then test the archive workflow. | Keep extracted records and suggestions separate. Measure time saved on real tasks. |
| Research | 27. Electrical connections. | Require a reference netlist and explicit review of uncertain joints. |

**Current state.** Tasks 13–15 are fixed in the current source. The comparison fix is in the [standalone viewer][webviewer] and the Windows bundle starting with 1.14.0. CAD and device checks remain open.

| Available now | Verified | Still open |
| --- | --- | --- |
| Website and [standalone HTML][webviewer] at [ccc9f7a][reviewed] | [Site checks][pages-run] cover 24 pages in three languages and Chromium downloads, printing and examples. [Firefox and WebKit][browser-run] passed Cyrillic search and the two-sheet download in order 3, 1 at 320 px | Test the new controls on physical phones |
| [Windows 1.13.2][win] and [Scoop][scoop-run] | Matching ZIP checksum, installation, shortcut and five DXF sheets | Repeat the installation check for 1.14.0 after verifying the new ZIP checksum |
| [A4 sample][trial-en] | 162 model entities, 66 labels, 11 groups. Terminal spacing is 102 mm in DXF and 102.042 mm in the [reference PDF](../examples/indicator.pdf) | KOMPAS import and physical print. The [AutoCAD report](AUTOCAD.md#english) covers an earlier A4 revision |

### 1. Fixes and regression checks

- [x] **13 · Comparison warnings.** The [comparison test](../verification/compare.py) uses unsupported line ends that leave identical previews. It checks A, B and both files on screen and in the PDF, then replaces them with a clean pair.
- [x] **14 · FreeCAD literal text.** The [experimental importer](../verification/README.md#fcstd) preserves `x^2`, `100%%`, spaces, Cyrillic and single percent signs. Reopened the FCStd in FreeCAD 1.0.0 on Debian 13. The A4 check covers 66 labels and their angles, four junctions and six arrowheads. Other versions remain untested.
- [x] **15 · KOMPAS section links.** [Sharing](../verification/sharing.py) and language changes keep `#steps` and `#formats` in English, Russian and German. Opening A4 from `#trial` keeps the guide section and gives the drawing its own `#a4` link. Unknown fragments and query strings are excluded.

### 2. Verify in CAD and on devices

Start with [one public A4 sheet][trial-en]. Report FRW and CDW separately in [issue #36][kompas]. Include the KOMPAS version, import settings, centre distance and differences from the PDF. A short comment is enough. Keep personal files private. Each untested path remains unconfirmed.

- [ ] **16 · FRW fragment.** Import the full DXF in millimetres at scale 1. Save and reopen in KOMPAS. Check the 102 mm spacing, Cyrillic, the 180° document number at the top, junctions and arrows. Try editing the R1 value of 330.
- [ ] **17 · CDW drawing.** Insert the separate copy into a 1:1 view. Expect 63 of 162 DXF model entities including 16 labels. The 99 omitted `SP_FRAME` entities include the title block and parts list. Check for one destination frame and download the full DXF again to confirm it is intact. Hidden fields may remain in the copy.
- [ ] **18 · Desktop CAD.** Repeat the measurement on the [revised A4](AUTOCAD.md#english). In the separate [34 mm example][demo-en], select R1 with a mouse, move it 5 mm and record how the fill, labels and wire behave. Include group selection settings in [#7][mouse].
- [ ] **10 · Phone and paper.** In the [lab][lab-en], measure 102 mm and find “Светодиод красный” in the PDF [on a phone][phone]. Check the round trip from the parts list to R1 in [Safari on a device][safari]. For a [paper test][paper], include printer model, stock, scale and margins. Aim for 102 mm at 1:1. With A4 and 5 mm margins expect 97.14 mm without extra binding or 89.86 mm with 15 mm extra on the left.

### 3. Before the next release

- [ ] **19 · Check the actual package.** Run the [Windows and Linux checks][native-run] and open the extracted viewer offline. Repeat the comparison in task 13 and the print checks in task 10, compare both DXFs in task 17 and verify XLSX and sheet order 3, 1. Run the separate [comparison, printing, sharing, folder and layout tests](../verification/README.md#browser). Review menu names on [German Windows][de]. List remaining CAD and device limitations in the release notes.
- [ ] **12 · Build provenance.** Evaluate [artifact attestations][attest] separately. Check a downloaded ZIP with `gh attestation verify`. Report the checksum, build provenance and [EXE signing status](SIGNING.md#english) separately.

### 4. Development sequence and acceptance criteria

These are proposed checks, with no release dates implied. Keep the original export intact and ship each improvement independently.

- [ ] **20 · Compare a DXF after a CAD save.** The [local checker][indicator-en] now matches 2D TEXT, simple single-line MTEXT at a fixed insertion point, LINE, CIRCLE, straight zero-width LWPOLYLINE, SOLID, round SP_DOT fills made of two semicircles and closed straight-sided SP_FILL boundaries. [Automated checks](../verification/dxf_changes.py) cover nine [controlled edits](TRANSFER.md#english) on A4, two changes to demo fills, a clean resave, reordered handles and overlapping labels. The [worker](../site/inspect.mjs) reports unmatched and unchecked records separately. For paired labels it reports style names and font settings separately. Next, validate desktop CAD copies, including loss of XDATA, curved wires, blocks and actual font substitution in print. Keep the task open until independent round trips confirm the scope.
- [ ] **21 · Dimensions, type 14.** Obtain paired sPlan saves and reference PDFs independently for SPL8 and SPL7. Cover short, horizontal, vertical and inclined lines, tolerances, manual values and a following object on a later sheet. Check decimal separators, arrows and the displayed value. Start with editable drawing elements. Claim native dimensions only after an edit and reopen in the target application. Never skip unknown bytes to recover another sheet.
- [ ] **22 · Appearance and scale.** Pair a print with each change of stripe, dash gap, corner, orientation, scale or unit. Keep 1:1 paper coordinates as the default. Confirm the model factor on two known distances before offering it. For every one of eight decorated wires either demonstrate the appearance or identify the simplified object on the preview. Verify that arrowheads and electrical junctions keep their distinct roles.
- [ ] **23 · SPL7 and sheet metadata.** Before accepting an encoding, compare examples with mixed scripts, Cyrillic, German and ambiguous short fields in 1251 and 1252. Preview the same choice before DXF and spreadsheet export. Preserve the existing seven metadata cases and five long descriptions. Confirm saved variables, reserved and empty sheets independently on editor saves.
- [ ] **24 · Parts review.** Explain why the graphic A4 gives zero stored components. Test 11 possible references on A4 and three on demo, alongside nine actual components on variants. Never add inferred components to the default list. Locate each candidate on the sheet, reject A4 in the title block, keep visually similar tags distinct, and ask about competing labels. For K8/K9 flag differing auxiliary fields without revealing their contents. On an independently labelled set measure false merges and review time relative to manual counting.
- [ ] **25 · Compare revisions.** Distinguish a moved component from a changed value or a new wire. Test repeated R1 on separate sheets, reordered sheets, 330 → 470, duplicate lines and one changed hidden field. Require an unambiguous sheet and reference before naming a change. Retain the visual overlay and both files’ warnings.
- [ ] **26 · Archive trial.** Compare the current folder workflow with an opt-in local ZIP input on two independent collections. Cover same names in different folders, mixed versions, errors, memory limits and cancellation. Measure time to find a sheet, successful exports and peak memory. Proceed only if users can finish faster without losing entries or increasing the current resource budgets.
- [ ] **27 · Connectivity research.** First publish a relay example with named pins, contact links, T and X junctions, gaps and a reference netlist. Inspect each ambiguous connection. An unnoticed merge or split blocks electrical export. Test one receiving program at a time. Keep direct FRW/CDW writers, KOMPAS-Electric project generation and board layout out of this sequence.

**How to measure progress.** Count accepted sheets over all attempted sheets per target and version, and publish the denominator, exclusions, unexplained changes and manual corrections. Use synthetic, public and independent user tests as separate sets. A pass requires reopening, checking dimensions, labels, symbols and the intended edit. Keep untested routes visible. Compare median time to a usable result on paired tasks before broadening the scope. Keep the relay, PDF links and Windows view-only ideas in the [earlier backlog][prior] until their specific use cases are confirmed.

**Feedback.** Reproduce suggestions, thank contributors and identify the tested version. Keep search checks to one brief monthly review. Prioritize problems that users can demonstrate with a public example.

## Русский

**1 января 2027 года · Перенос в САПР с проверкой результата.** Два главных вопроса для инженера — всё ли перенеслось и можно ли изменить одну деталь, сохранить и открыть чертёж без посторонних изменений. [Результаты испытаний и ссылки на код](TRANSFER.md#русский).

| Порядок | Задачи | Когда двигаться дальше |
| --- | --- | --- |
| Сейчас | 16–19, 10 и 12. Параллельно с проверками САПР сверить комплект Windows. Продолжить 20 на копиях из настольных САПР и собрать образцы для 21. | По каждой версии САПР и способу импорта есть отдельный статус. Выпуск архива сам по себе не подтверждает совместимость. |
| Следом | 20–23. Сравнение после сохранения, чтение размеров и точные предупреждения на листе. | Пользователь может найти отличия и понять границы проверки. |
| Затем | 24–26. Перечень, сравнение редакций и пилот на архиве. | Подсказки отделены от извлечённых данных. Измерено время работы с реальными задачами. |
| Исследование | 27. Электрические связи. | Нужен эталон цепей и явная проверка спорных точек. |

**Текущее состояние.** Задачи 13–15 закрыты в исходном коде. Исправление сравнения есть в [автономном HTML][webviewer] и в архиве для Windows начиная с версии 1.14.0. Остаются проверки в САПР и на устройствах.

| Что доступно | Что проверено | Что ещё нужно |
| --- | --- | --- |
| [HTML для работы без сети][webviewer] и сайт на [ccc9f7a][reviewed] | [Проверки сайта][pages-run] охватили 24 страницы на трёх языках, выгрузку и печать в Chromium. [Firefox и WebKit][browser-run] при ширине 320 пикселей прошли тесты поиска по кириллице и выгрузки листов 3 и 1 в заданном порядке | Проверить новые кнопки на телефонах |
| [Windows 1.13.2][win] и [Scoop][scoop-run] | Совпала контрольная сумма ZIP. Проверены установка, ярлык и пять листов DXF | Повторить проверку установки 1.14.0 после сверки контрольной суммы нового архива |
| [Пример А4][trial-ru] | 162 объекта, 66 надписей, 11 групп. Между центрами XT1 и XT2 в DXF 102 мм, в [эталонном PDF](../examples/indicator.pdf) 102,042 мм | Проверить импорт в КОМПАС и распечатку на бумаге. [Отчёт AutoCAD](AUTOCAD.md#русский) относится к прежней редакции А4 |

### 1. Исправления и проверки

- [x] **13 · Предупреждения при сравнении.** В [тесте](../verification/compare.py) неизвестные окончания линий дают одинаковые изображения. Проверяем предупреждения для A, B и обоих файлов на экране и в PDF. После замены на два одинаковых файла без предупреждений они снова отмечаются как совпадающие.
- [x] **14 · Спецсимволы в FreeCAD.** После [импорта](../verification/README.md#fcstd) и повторного открытия FCStd в FreeCAD 1.0.0 на Debian 13 сохранились `x^2`, `100%%`, пробелы, кириллица и одиночный процент. На А4 проверены 66 надписей и их углы, четыре узла и шесть наконечников. Другие версии ещё не проверяли.
- [x] **15 · Ссылки на разделы КОМПАС.** [«Поделиться»](../verification/sharing.py) и смена языка сохраняют `#steps` и `#formats` на русском, английском и немецком. При открытии А4 из `#trial` ссылка на раздел сохраняется. У самого примера остаётся `#a4`. Неизвестные фрагменты и параметры запроса отбрасываются.

### 2. Что проверить на реальных схемах и устройствах

Начать с [одного учебного листа][trial-ru]. Результаты FRW и CDW записывать отдельно в [задачу № 36][kompas]. Нужны версия КОМПАС, режим чтения, размер по центрам и отличия от PDF. Достаточно короткого комментария без рабочих файлов. Успешная проверка FRW оставляет вопрос о CDW открытым, и наоборот.

- [ ] **16 · Фрагмент FRW.** Прочитать полный DXF в миллиметрах с коэффициентом 1. Сохранить в КОМПАС и открыть заново. Измерить 102 мм, сверить кириллицу, поворот верхнего обозначения на 180°, точки и стрелки. Попробовать отредактировать «330» у R1.
- [ ] **17 · Чертёж CDW.** Вставить в текущий вид 1:1 копию без рамки. На А4 из 162 объектов должны остаться 63, включая 16 надписей. В число 99 исключённых объектов слоя `SP_FRAME` входят штамп и перечень. Проверить, что своя рамка чертежа одна, а повторная загрузка полного DXF возвращает весь лист. Скрытые поля могут оставаться в копии.
- [ ] **18 · Настольная САПР.** Повторить измерение на [обновлённом А4](AUTOCAD.md#русский). На отдельном [примере 34 мм][demo-ru] выбрать R1 мышью, сдвинуть на 5 мм и отметить, что произошло с заливкой, надписями и проводом. Указать режим выбора групп в [№ 7][mouse].
- [ ] **10 · Телефон и бумага.** На [практикуме][lab-ru] измерить 102 мм и найти «Светодиод красный» в сохранённом PDF [с телефона][phone]. В [Safari на устройстве][safari] отдельно проверить переход из перечня к R1 и обратно. Для [бумажного замера][paper] указать модель принтера, бумагу, масштаб и поля. При печати 1:1 цель 102 мм. При подгонке А4 с полями 5 мм ожидается 97,14 мм без дополнительной подшивки или 89,86 мм с отступом 15 мм.

### 3. Перед следующим выпуском

- [ ] **19 · Проверить сам архив.** Прогнать [проверки Windows и Linux][native-run] и открыть HTML из только что распакованного ZIP без сети. Повторить проверки из пунктов 13 и 10, сравнить обычный DXF и копию из пункта 17, проверить XLSX и порядок листов 3, 1. Запустить отдельные [тесты сравнения, печати, ссылок, папок и компоновки](../verification/README.md#browser). Сверить названия команд на [немецкой Windows][de]. В описании выпуска перечислить ограничения по САПР и устройствам.
- [ ] **12 · Происхождение сборки.** Отдельно оценить [аттестацию архива][attest] и проверить скачанный ZIP через `gh attestation verify`. Контрольная сумма, подтверждение происхождения и [цифровая подпись EXE](SIGNING.md#русский) отвечают на разные вопросы.

### 4. Порядок разработки и критерии приёмки

Это план проверок без обещаний по датам. Сохраняем исходный экспорт и выпускаем изменения по отдельности.

- [ ] **20 · Сравнение DXF после сохранения в САПР.** [Локальная проверка][indicator-ru] сопоставляет плоские TEXT, простые однострочные MTEXT с неизменной точкой вставки, LINE, CIRCLE, прямолинейные LWPOLYLINE без ширины, SOLID, круглые заливки SP_DOT из двух полуокружностей и замкнутые многоугольники SP_FILL. [Автотест](../verification/dxf_changes.py) охватывает девять [контрольных правок](TRANSFER.md#русский) на А4, две правки заливок в demo, пересохранение без правок, смену идентификаторов и наложение надписей. [Проверка](../site/inspect.mjs) отдельно показывает объекты без пары и объекты за пределами проверки. У пар надписей сверяются имена стилей и параметры шрифтов. Дальше нужны копии из настольных САПР с потерей XDATA, кривыми проводами, блоками и проверкой реальной подстановки шрифтов при печати. Задача остаётся открытой до независимой сверки.
- [ ] **21 · Размеры типа 14.** Получить парные сохранения и эталонные PDF отдельно для SPL8 и SPL7. Покрыть короткий, горизонтальный, вертикальный и наклонный размеры, допуски, ручное значение, следующий объект и следующий лист. Сверить разделитель дробной части, стрелки и видимую надпись. Начать с редактируемых графических элементов. Родной размер САПР заявлять только после правки и повторного открытия. Не пропускать неизвестные байты для поиска другого листа.
- [ ] **22 · Оформление и масштаб.** При смене полос, цвета промежутка, вида угла, поворота, масштаба и единиц сверять результат с печатью. По умолчанию оставить миллиметры бумаги 1:1. Масштаб модели подтвердить на двух контрольных расстояниях. Для каждой из восьми линий подтвердить вид или показать упрощённый объект прямо на схеме. Отличать наконечники стрелок от точек соединения.
- [ ] **23 · SPL7 и свойства листов.** На смешанном тексте, кириллице, немецких и неоднозначных коротких полях показывать результат выбора 1251 или 1252 до экспорта. Согласовать просмотр, DXF и таблицу. Сохранить семь проверок метаданных и пять длинных описаний. На отдельных сохранениях редактора сверить переменные, резервные и пустые листы.
- [ ] **24 · Сверка перечня.** Объяснить, почему А4 из графических групп даёт ноль записанных компонентов. Проверить 11 возможных обозначений на А4, три на demo и девять записанных компонентов на variants. Догадки не должны попадать в перечень автоматически. Показывать каждую позицию на листе, исключить А4 из штампа, различать похожие буквы и спрашивать при неоднозначности. У K8/K9 отмечать различие дополнительных полей без раскрытия значений. На независимой разметке измерять число ошибочных объединений и время сверки относительно ручного подсчёта.
- [ ] **25 · Сравнение редакций.** Разделить перенос детали, изменение номинала и новый провод. Проверить разные R1 на нескольких листах, смену порядка листов, 330 → 470, совпадающие линии и изменение скрытого поля. Называть изменение только при однозначном соответствии листа и позиции. Сохранить графическое наложение и предупреждения обоих файлов.
- [ ] **26 · Работа с архивом.** На двух независимых подборках сравнить текущую работу с папкой и локальное открытие ZIP. Проверить одинаковые имена в разных папках, смешанные версии, ошибки, лимиты и отмену. Измерять время до нужного листа, успешные выгрузки и пик памяти. Развивать режим при экономии времени без пропавших файлов и увеличения действующих лимитов.
- [ ] **27 · Электрические связи.** Подготовить пример реле с известными выводами, связями контактов, пересечениями Т и Х, зазорами и эталонным списком цепей. Каждое спорное соединение должно быть проверено. Любое незамеченное объединение или разделение цепей блокирует электрический экспорт. Проверять одну принимающую программу за раз. Прямую запись FRW и CDW, генерацию проектов КОМПАС-Электрик и разводку плат в этот план не включаем.

**Как измерять результат.** Для каждой программы и версии публиковать число принятых листов из всех попыток, исключения, необъяснённые изменения и ручные исправления. Раздельно учитывать искусственные примеры, открытые проекты и независимые проверки пользователей. Успех засчитывать после повторного открытия, сверки размеров, надписей, символов и сделанной правки. Сохранять статус непроверенных маршрутов. На одинаковых задачах сравнивать медианное время до пригодного результата. В [архиве идей][prior] остаются связи реле, переходы внутри PDF и просмотр из Проводника до подтверждения соответствующих сценариев.

**Обратная связь.** Проверять воспроизводимость предложений, благодарить авторов и указывать версию, в которой подтверждён результат. Для поиска достаточно одной короткой проверки в месяц. Приоритет у реальных затруднений, которые можно показать на открытом примере.

## Completed / Выполнено

The original task numbers are retained. Items 10 and 12 remain open above.

Сохранена нумерация первого плана. Задачи 10 и 12 остаются открытыми.

| № | Result / Результат | Evidence / Проверка |
| --- | --- | --- |
| 01 | Ordered DXF and Excel downloads / Порядок выгрузки DXF и Excel | [3, 1](../verification/xlsx.py) |
| 02 | Five DXF references / Пять эталонных листов | [Regression](../verification/README.md#dxf-regression) |
| 03 | Go 1.27.5 | [Windows, Linux][native03] · [Web][web03] |
| 04 | Two samples in the checker / Два примера в проверке DXF | [34 mm][demo-en] · [102 mm][indicator-en] · [34 мм][demo-ru] · [102 мм][indicator-ru] |
| 05–07 | Filter by reason, locate a part, distinguish repeats / Фильтр по причине, переход к детали и различение повторов | [R1][example-en] · [Пример][example-ru] |
| 08 | Open the list before building a drawing / Открытие перечня до построения чертежа | [1, 10, 100](../verification/listing.py) |
| 09 | Independent AutoCAD 2024 Core Console report / Независимый отчёт magixx259 | [#2][cad] · [AutoCAD](AUTOCAD.md) |
| 11 | Scheduled Firefox and WebKit checks / Регулярная проверка Firefox и WebKit | [Tests](../verification/cross_browser.py) · [Run][browser-run] |

## Baseline

**Historical measurements / Архив замеров**

[Source revision / Исходный код][snapshot] · 2026-12-30 · [Public samples / Открытые примеры](COMPARISON.md#inputs)

### Components / Компоненты

Eight SPL8 projects, 24 sheets. Five files contained component records. The second worksheet lists one primary reason for each of the 283 rows needing review. A row can have other problems too.

Из восьми проектов с 24 листами в пяти были записи компонентов. Для каждой из 283 спорных записей указана одна основная причина. В одной строке могут быть и другие проблемы.

| Result / Результат | Records / Записей |
| --- | ---: |
| Counted / Учтено | 54 |
| Hidden fields / Скрытые поля | 68 |
| Check reference / Уточнить обозначение | 64 |
| Duplicate reference / Повтор обозначения | 57 |
| Missing reference / Нет обозначения | 49 |
| Missing value / Нет значения | 45 |
| **Total / Всего** | **337** |

All 58 numeric-only references in the group of 64 came from one project. Of those, 49 also lacked a value. Check any proposed grouping rule on independently labelled projects. Track incorrect merges and time spent checking a drawing.

Все 58 цифровых обозначений из группы 64 встретились в одном проекте. У 49 из них отсутствует и значение. Новые правила группировки проверяем на других, независимо размеченных схемах. Важны ошибочные объединения и время, затраченное на сверку.

### Excel preview / Открытие перечня

These timings predate task 08. The [current fixture](../verification/listing.py) has a different number of rows per sheet and opens the table first. Compare speeds only with the same input and hardware.

Эти замеры сделаны до задачи 08. В [текущем тесте](../verification/listing.py) другое число строк на лист, а перечень открывается первым. Для сравнения скорости нужны одинаковые данные и оборудование.

| Sheets / Листы | Rows / Строки | DXF or ZIP ready / Готов DXF или ZIP, ms | Table visible / Таблица открыта, ms |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 420 | 1181 |
| 10 | 30 | 817 | 1271 |
| 100 | 300 | 2205 | 3545 |

Medians from file selection, in milliseconds. One warm-up, three runs per size in rotating order. Repeated the first sheet of [variants.spl8](../examples/variants.spl8). Chromium 159 on localhost, 390 × 780 emulation on a shared host. The visibility marker was removal of `hidden` from `#count-view`. In all nine runs the first worker returned a DXF or ZIP before a second worker prepared the list. Measure again on the same machine before and after changing this path.

В обеих колонках отсчёт идёт от выбора файла. Приведена медиана трёх прогонов после прогрева. Повторяли первый лист примера, меняя порядок запусков. Во всех девяти опытах до перечня создавался DXF или ZIP. Контрольная точка — снятие атрибута `hidden` у `#count-view`. Chromium 159, 390 × 780, локальный сервер на общей машине. Для 100 листов разброс 2,54–4,50 с. Скорость на телефоне проверяется отдельно.

### Builds / Сборки

| Go | converter.wasm, bytes / байт | SPlanViewer.html, bytes / байт | ZIP Windows x64, bytes / байт |
| --- | ---: | ---: | ---: |
| 1.25.5 | 4,917,318 | 6,843,792 | 3,260,918 |
| 1.26.12 | 5,033,879 | 6,999,208 | 3,364,991 |
| 1.27.5 | 6,417,497 | 8,844,032 | 3,887,479 |

Local Linux builds using [the packaging script](../scripts/package.py). Checked both worksheet values, 13 BMPs and 24 DXFs from the Linux CLI. Compare DXF bytes after normalizing only the values of `$TDCREATE`, `$TDUCREATE`, `$TDUPDATE`, `$TDUUPDATE`, `$FINGERPRINTGUID` and `$VERSIONGUID` in HEADER. All matched.

Собрали три версии в Linux. У консольных сборок совпали значения обеих вкладок XLSX, 13 BMP и 24 DXF после исключения значений только шести указанных полей заголовка. При смене компилятора сравниваем содержимое архивов, при повторной сборке теми же инструментами дополнительно сверяем сам дистрибутив.

[Go update][pr03]. Rebuilding the same source with Go 1.27.5 increased the WebAssembly file by 30.5%, the offline viewer by 29.2% and the ZIP by 19.2% over 1.25.5. The EXE grew from 3,138,048 to 3,276,288 bytes (+4.4%). The Linux build with 1.25.5 reproduced the [v1.11.0 ZIP][release]. With 1.27.5, the [native Windows job][native03] produced the same ZIP digest as Linux. It ran the extracted EXE and tested both viewer downloads in Chromium.

[Обновление Go][pr03]. На тех же исходниках с Go 1.27.5 размер WebAssembly вырос на 30,5%, автономного просмотрщика — на 29,2%, архива — на 19,2%. EXE вырос с 3 138 048 до 3 276 288 байт (+4,4%). На 1.25.5 в Linux воспроизвели [архив 1.11.0][release]. На 1.27.5 контрольные суммы ZIP из Linux и [Windows][native03] совпали. В Windows запустили распакованный EXE и проверили выгрузку XLSX и DXF в Chromium.

### Working agreement / Как работать по плану

One small change per review. Start with a failing example, make it pass, then run an unrelated control. Compare the same measurement before and after. For changes made with an assistant, repeat the check independently using the public sample. A second reader should verify output from the converter. Tick the item in both languages and link the evidence. If a test is intermittent, keep the first failure and investigate it.

Одно изменение за один шаг. Сначала воспроизвести проблему на примере, затем исправить её и проверить соседнюю функцию. Для изменений с помощью ИИ повторить проверку на открытом примере. Результат конвертации прочитать другой программой. Отмечать выполненную задачу на двух языках со ссылкой на результат. Если повторный запуск прошёл, сохранить сведения о первом сбое и выяснить причину.

- [Go support policy](https://go.dev/doc/devel/release) · [Go 1.27, JSON and compression](https://go.dev/doc/go1.27) · [WebAssembly runtime](https://go.dev/wiki/WebAssembly)
- [KiCad 10, symbol fields](https://docs.kicad.org/10.0/en/eeschema/eeschema.html) · [sPlan 8 manual](https://www.abacom-online.de/PDF/sPlan80_UK.pdf#page=66) · [QElectroTech PDF links](https://qelectrotech.org/bugtracker/view.php?id=260) · [PDF portability](https://qelectrotech.org/forum/viewtopic.php?id=3175)
- [Small changes](https://dora.dev/capabilities/working-in-small-batches/) · [Search reports](https://developers.google.com/search/blog/2026/12/search-generative-ai-insights) · [Playwright browsers](https://playwright.dev/python/docs/browsers) · [Contributing](../.github/CONTRIBUTING.md)

[demo-en]: https://oopssec.github.io/splan2dxf/splan-to-dxf/#demo
[indicator-en]: https://oopssec.github.io/splan2dxf/splan-to-dxf/#indicator
[demo-ru]: https://oopssec.github.io/splan2dxf/ru/splan-v-dxf/#demo
[indicator-ru]: https://oopssec.github.io/splan2dxf/ru/splan-v-dxf/#indicator
[pr03]: https://github.com/OopsSec/splan2dxf/pull/5
[native03]: https://github.com/OopsSec/splan2dxf/actions/runs/52686910891
[web03]: https://github.com/OopsSec/splan2dxf/actions/runs/52686910860
[release]: https://github.com/OopsSec/splan2dxf/releases/tag/v1.11.0
[snapshot]: https://github.com/OopsSec/splan2dxf/tree/4a102fdb599ec240024d417eb96e55f73555a83d
[example-en]: https://oopssec.github.io/splan2dxf/splan-to-excel/#sheets
[example-ru]: https://oopssec.github.io/splan2dxf/ru/splan-v-excel/#sheets
[mouse]: https://github.com/OopsSec/splan2dxf/issues/7
[cad]: https://github.com/OopsSec/splan2dxf/issues/2
[de]: https://github.com/OopsSec/splan2dxf/issues/3
[ideas]: https://github.com/OopsSec/splan2dxf/discussions/categories/ideas
[attest]: https://docs.github.com/en/actions/concepts/security/artifact-attestations

[reviewed]: https://github.com/OopsSec/splan2dxf/tree/ccc9f7ae7cfbd95c7e115f99244cd878d5817ded
[webviewer]: https://oopssec.github.io/splan2dxf/SPlanViewer.html
[win]: https://github.com/OopsSec/splan2dxf/releases/tag/v1.13.2
[native-run]: https://github.com/OopsSec/splan2dxf/actions/runs/53077605727
[pages-run]: https://github.com/OopsSec/splan2dxf/actions/runs/53077605717
[browser-run]: https://github.com/OopsSec/splan2dxf/actions/runs/52848600297
[scoop-run]: https://github.com/OopsSec/splan2dxf/actions/runs/52839016674
[trial-en]: https://oopssec.github.io/splan2dxf/splan-to-kompas/#trial
[trial-ru]: https://oopssec.github.io/splan2dxf/ru/splan-v-kompas/#trial
[lab-en]: https://oopssec.github.io/splan2dxf/splan-lab/
[lab-ru]: https://oopssec.github.io/splan2dxf/ru/praktikum-splan/
[kompas]: https://github.com/OopsSec/splan2dxf/issues/36
[phone]: https://github.com/OopsSec/splan2dxf/issues/17
[safari]: https://github.com/OopsSec/splan2dxf/issues/13
[paper]: https://github.com/OopsSec/splan2dxf/discussions/20
[prior]: https://github.com/OopsSec/splan2dxf/blob/24c367ce681462f7db53f06825461ccd58187f99/docs/ROADMAP.md
