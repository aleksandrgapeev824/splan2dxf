package converter

import (
	"errors"
	"fmt"
	"os"
	"runtime"
	"strings"
)

// A language belongs to a single invocation. The wire format, coordinates,
// layer names, filenames and all user-provided labels are language-independent.
type language uint8

const (
	english language = iota
	russian
)

func selectedLanguage(name string, fallback language) (language, bool) {
	switch strings.ToLower(name) {
	case "auto":
		return fallback, true
	case "ru":
		return russian, true
	case "en":
		return english, true
	}
	return fallback, false
}

// A Windows LANGID carries the primary language in its low ten bits.
func windowsLanguage(id uint16) language {
	if id&0x3ff == 0x19 {
		return russian
	}
	return english
}

func envLanguage(get func(string) string) language {
	for _, key := range []string{"LC_ALL", "LC_MESSAGES", "LANG"} {
		tag := strings.TrimSpace(get(key))
		if tag == "" {
			continue
		}
		if i := strings.IndexAny(tag, "-_.@"); i >= 0 {
			tag = tag[:i]
		}
		if strings.EqualFold(tag, "ru") {
			return russian
		}
		break
	}
	return english
}

func (l language) tr(key messageKey) string { return messages[key][l] }

func (l language) pathError(err error) string {
	var path *os.PathError
	if errors.As(err, &path) {
		switch {
		case errors.Is(err, os.ErrNotExist):
			return fmt.Sprintf(l.tr(msgNoPath), path.Path)
		case errors.Is(err, os.ErrPermission):
			return fmt.Sprintf(l.tr(msgDenied), path.Path)
		}
	}
	return err.Error()
}

func (l language) help(exe string) string {
	var lines []string
	if runtime.GOOS == "windows" {
		lines = append(lines, l.tr(msgWinUsage), "")
	}
	lines = append(lines,
		fmt.Sprintf(l.tr(msgUsage), exe),
		"",
		"--lang en|ru   "+l.tr(msgLangFlag),
		"--quiet        "+l.tr(msgQuiet),
		"--zip          "+l.tr(msgZipFlag),
		"--xlsx         "+l.tr(msgXLSXFlag),
		"--sheets 3,1-2 "+l.tr(msgSheetFlag),
		"--encoding     "+l.tr(msgEncoding),
		"--librecad     "+l.tr(msgLibreCAD),
		fmt.Sprintf("-o %-12s%s", l.tr(msgFolderArg), l.tr(msgOutputFolder)),
		"--version      "+l.tr(msgVersionFlag),
		"--help         "+l.tr(msgHelpFlag),
		"",
		l.tr(msgUsageHint),
	)
	return strings.Join(lines, "\r\n")
}

// Add one key and a pair of translations for each new user-facing message.
// TestMessageCatalog checks missing strings and formatting arguments.
type messageKey uint8

const (
	msgRegular messageKey = iota
	msgInputSize
	msgNoName
	msgBadExtension
	msgLegacyFile
	msgEmptyInput
	msgNoWrite
	msgSheetError
	msgImageName
	msgSaveError
	msgEmptyFolder
	msgMore
	msgQuiet
	msgZipFlag
	msgXLSXFlag
	msgXLSXConflict
	msgXLSXName
	msgXLSXSaved
	msgXLSXLimit
	msgXLSXCell
	msgXLSXEmpty
	msgXLSXEncoding
	msgSheetFlag
	msgSheetList
	msgSheetRepeat
	msgSheetOutside
	msgLibreCAD
	msgEncoding
	msgBadEncoding
	msgCheckEncoding
	msgZipName
	msgZipSaved
	msgOutputFolder
	msgVersionFlag
	msgAbout
	msgMissingFile
	msgSaved
	msgBatchSummary
	msgCounts
	msgKeepImages
	msgReview
	msgProblems
	msgChoosePath
	msgSystemFolder
	msgFilter
	msgPicker
	msgRestoreFolder
	msgManyFiles
	msgDialogError
	msgNewline
	msgFontSize
	msgTextBox
	msgMask
	msgZeroLine
	msgDegenerateFill
	msgLineEnd
	msgBMPDimensions
	msgImageBox
	msgLargeSheet
	msgLineStyle
	msgJunction
	msgLineDecoration
	msgVertexCurve
	msgPolygon
	msgVertexArc
	msgSplitLabel
	msgLibreGlyph
	msgDXFType
	msgEOF
	msgDecodedSize
	msgCount
	msgUnits
	msgSurrogate
	msgSurrogatePair
	msgLegacyBytes
	msgLegacyLength
	msgFontBytes
	msgFontLength
	msgCoordinate
	msgZlib
	msgBMPSize
	msgBMPLength
	msgBMPDecode
	msgBMPStream
	msgBMPFormat
	msgBMPLayout
	msgBMPBounds
	msgObjects
	msgDepth
	msgUnsupported
	msgGroupItems
	msgVertices
	msgTooFewVertices
	msgTextLines
	msgLinesShort
	msgSheetSize
	msgSheetObjects
	msgFooter
	msgFooterLength
	msgNextSheet
	msgFileSize
	msgSignature
	msgHTMLPage
	msgLFSPointer
	msgSheets
	msgNoSheets
	msgReadError
	msgLangFlag
	msgBadLanguage
	msgOptions
	msgOptionOrder
	msgHelpFlag
	msgWinUsage
	msgUsage
	msgUsageHint
	msgFolderArg
	msgNoPath
	msgDenied
	messageCount
)

var messages = [messageCount][2]string{
	msgRegular:        {"Choose a regular sPlan 7 or 8 file", "нужен обычный файл sPlan 7 или 8"},
	msgInputSize:      {"File size exceeds 256 MiB", "файл превышает 256 МиБ"},
	msgNoName:         {"Could not find an unused filename for the DXF", "не найдено свободное имя для DXF"},
	msgLegacyFile:     {"Open the original .spl in sPlan 8 and save a copy as .spl8. Renaming the file does not convert it.", "откройте исходный .spl в sPlan 8 и сохраните копию в формате .spl8. Простое переименование не поможет."},
	msgEmptyInput:     {"0x0: empty file. Choose a saved sPlan 7 or 8 drawing.", "0x0: пустой файл. Выберите сохранённый чертёж sPlan 7 или 8."},
	msgBadExtension:   {"Select a .spl8 or .spl7 drawing", "выберите чертёж .spl8 или .spl7"},
	msgNoWrite:        {"Cannot write to the selected folder. Copy the drawing to Documents and try again (%w)", "нет доступа для записи в выбранную папку. Скопируйте схему в Документы и повторите попытку (%w)"},
	msgSheetError:     {"Sheet %d: %w", "лист %d: %w"},
	msgImageName:      {"Image filename already in use: %s", "имя файла изображения уже занято: %s"},
	msgSaveError:      {"Could not save %s (%w)", "не удалось сохранить %s (%w)"},
	msgEmptyFolder:    {"No .spl8 or .spl7 files in “%s”", "В папке «%s» нет файлов .spl8 или .spl7"},
	msgMore:           {"\r\n… and %d more", "\r\n… и ещё %d"},
	msgEncoding:       {"sPlan 7 text encoding (auto, 1251, 1252)", "Кодировка текста sPlan 7 (auto, 1251, 1252)"},
	msgBadEncoding:    {"Use --encoding auto, 1251 or 1252.", "Укажите --encoding auto, 1251 или 1252."},
	msgCheckEncoding:  {"sPlan 7 (beta) · Windows-%s. Check labels and line ends.", "sPlan 7 (бета) · Windows-%s. Проверьте надписи и окончания линий."},
	msgLibreCAD:       {"Use LibreCAD text and line styles", "Текст и линии для LibreCAD"},
	msgZipFlag:        {"One ZIP per project with DXF sheets and their images", "Один ZIP на проект с листами DXF и их изображениями"},
	msgXLSXFlag:       {"Save one component list per project as *_parts.xlsx instead of DXF", "Сохранить перечень компонентов каждого проекта в *_parts.xlsx вместо DXF"},
	msgXLSXConflict:   {"--xlsx cannot be combined with --zip or --librecad.", "Нельзя сочетать --xlsx с --zip или --librecad."},
	msgXLSXName:       {"Could not find an unused XLSX filename", "Не найдено свободное имя для XLSX"},
	msgXLSXSaved:      {"XLSX files saved: %d. Component rows: %d.\r\n", "Создано файлов XLSX: %d. Строк с компонентами: %d.\r\n"},
	msgXLSXLimit:      {"XLSX exceeds 20,000 components or 16 MiB of uncompressed XML per worksheet. Select fewer sheets with --sheets.", "Превышен лимит XLSX в 20 000 компонентов или 16 МиБ несжатого XML на вкладку. Выберите меньше листов с помощью --sheets."},
	msgXLSXCell:       {"An XLSX cell exceeds 32,767 UTF-16 code units. Shorten the source field or use CSV in the viewer.", "В ячейке XLSX больше 32 767 единиц UTF-16. Сократите исходное поле или сохраните CSV в просмотрщике."},
	msgXLSXEmpty:      {"No components on the selected sheets. No XLSX file created.", "На выбранных листах нет компонентов. Файл XLSX не создан."},
	msgXLSXEncoding:   {"sPlan 7 (beta) · Windows-%s. Check the component text.", "sPlan 7 (бета) · Windows-%s. Проверьте текст в таблице."},
	msgSheetFlag:      {"Select sheets by number, starting at 1. Default is all sheets.", "Номера листов с единицы. По умолчанию выбраны все листы."},
	msgSheetList:      {"Invalid --sheets list. Use numbers from 1 to 10000, e.g. 3,1-2 or 5-3. Use * for all sheets.", "Неверный список --sheets. Укажите номера от 1 до 10000, например 3,1-2 или 5-3. Для всех листов укажите *."},
	msgSheetRepeat:    {"Sheet %d occurs more than once in --sheets.", "Лист %d указан в --sheets несколько раз."},
	msgSheetOutside:   {"Sheet %d does not exist. Number of sheets in this project: %d.", "Нет листа %d. Всего листов в проекте: %d."},
	msgZipName:        {"Could not find an unused ZIP filename", "Не найдено свободное имя для ZIP"},
	msgZipSaved:       {"ZIP archives saved: %d. Extract all files before opening a DXF.\r\n", "Создано ZIP-архивов: %d. Перед открытием DXF распакуйте архив целиком.\r\n"},
	msgQuiet:          {"Run without dialogs", "Работать без диалоговых окон"},
	msgOutputFolder:   {"Output folder", "Папка для сохранения"},
	msgVersionFlag:    {"Show version", "Показать версию"},
	msgAbout:          {"\r\nDXF 2010  ·  millimetres  ·  1:1", "\r\nDXF 2010  ·  миллиметры  ·  1:1"},
	msgMissingFile:    {"No .spl8 or .spl7 file specified", "Не указан файл .spl8 или .spl7"},
	msgSaved:          {"Drawing saved\r\n", "Чертёж сохранён\r\n"},
	msgBatchSummary:   {"Source files processed: %d. DXF files created: %d.\r\n", "Обработано файлов %d. Создано DXF %d.\r\n"},
	msgCounts:         {"Objects: %d   ·   Text labels: %d   ·   Scale 1:1", "Объектов %d   ·   Надписей %d   ·   Масштаб 1:1"},
	msgKeepImages:     {"Keep the BMP files in the same folder as the drawings.", "Храните файлы BMP в одной папке с чертежами."},
	msgReview:         {"Check the following details\r\n", "Проверьте оформление\r\n"},
	msgProblems:       {"Could not process\r\n", "Не удалось обработать\r\n"},
	msgChoosePath:     {"Specify a path to a .spl8 or .spl7 file", "укажите путь к файлу .spl8 или .spl7"},
	msgSystemFolder:   {"Could not locate the Windows system folder (%v)", "не удалось определить системную папку Windows (%v)"},
	msgFilter:         {"sPlan 7 / 8 drawings (*.spl8, *.spl7)\x00*.spl8;*.spl7\x00All files (*.*)\x00*.*\x00\x00", "Чертежи sPlan 7 / 8 (*.spl8, *.spl7)\x00*.spl8;*.spl7\x00Все файлы (*.*)\x00*.*\x00\x00"},
	msgPicker:         {"Select sPlan 7 / 8 drawings", "Выберите чертежи sPlan 7 / 8"},
	msgRestoreFolder:  {"Could not restore the working folder (%w)", "не удалось восстановить рабочую папку (%w)"},
	msgManyFiles:      {"Too many files selected. Try smaller batches.", "слишком много файлов, выберите их несколькими группами"},
	msgDialogError:    {"Windows file selection failed (code 0x%04X)", "ошибка выбора файлов в Windows (код 0x%04X)"},
	msgNewline:        {"0x%X: unexpected line break or NUL in a label", "0x%X: недопустимый перенос строки или нулевой символ в надписи"},
	msgFontSize:       {"0x%X: invalid text size", "0x%X: неверный размер текста"},
	msgTextBox:        {"0x%X: empty text frame", "0x%X: пустая рамка текста"},
	msgMask:           {"0x%X: empty mask", "0x%X: пустая маска"},
	msgZeroLine:       {"Zero-length path omitted", "Пропущена линия нулевой длины"},
	msgDegenerateFill: {"Skipped a fill with fewer than three non-collinear points", "Пропущена заливка без трёх неколлинеарных точек"},
	msgLineEnd:        {"Unknown line ending %d", "Неизвестное окончание линии %d"},
	msgBMPDimensions:  {"0x%X: invalid BMP dimensions", "0x%X: некорректный размер BMP"},
	msgImageBox:       {"0x%X: empty image frame", "0x%X: пустая рамка изображения"},
	msgLargeSheet:     {"Drawing exceeds the per-sheet size limit", "слишком большой объём чертежа для одного листа"},
	msgLineStyle:      {"Unknown line type replaced with a continuous line", "Неизвестный тип линии заменён сплошным"},
	msgJunction:       {"0x%X: invalid junction diameter", "0x%X: неверный диаметр узла"},
	msgLineDecoration: {"Additional line styling was simplified", "Дополнительное оформление линии упрощено"},
	msgVertexCurve:    {"Curve reconstructed from vertices", "Кривая восстановлена по вершинам"},
	msgPolygon:        {"0x%X: too few polygon vertices", "0x%X: недостаточно точек многоугольника"},
	msgVertexArc:      {"Arc or ellipse reconstructed from vertices", "Дуга или эллипс восстановлены по вершинам"},
	msgLibreGlyph:     {"The bundled LibreCAD font lc_opengost-ar lacks some characters. Check the text or change the font in CAD.", "В шрифте LibreCAD lc_opengost-ar нет некоторых символов. Проверьте надписи или смените шрифт в САПР."},
	msgSplitLabel:     {"A long label was split into adjacent TEXT objects", "Длинная надпись разделена на соседние объекты TEXT"},
	msgDXFType:        {"0x%X: unknown object type %d", "0x%X: неизвестный тип %d"},
	msgEOF:            {"unexpected end of file, need %d bytes, %d remaining", "неожиданный конец файла, требуется байтов %d, доступно %d"},
	msgDecodedSize:    {"decoded data exceeds the limit of %d MiB", "превышен лимит данных после разбора (%d МиБ)"},
	msgCount:          {"invalid count of %s (%d, limit %d)", "недопустимое количество %s (%d, предел %d)"},
	msgUnits:          {"UTF-16 code units", "элементов UTF-16"},
	msgSurrogate:      {"unpaired UTF-16 surrogate", "непарный суррогат UTF-16"},
	msgSurrogatePair:  {"invalid UTF-16 surrogate pair", "ошибочная пара UTF-16"},
	msgLegacyBytes:    {"bytes in a single-byte string", "байтов однобайтовой строки"},
	msgLegacyLength:   {"inconsistent string lengths", "не совпадают длины строки"},
	msgFontBytes:      {"bytes in font name", "байт в имени шрифта"},
	msgFontLength:     {"inconsistent font name lengths", "не совпадают длины имени шрифта"},
	msgCoordinate:     {"invalid coordinate or angle", "недопустимая координата или угол"},
	msgZlib:           {"cannot open compressed image stream (%v)", "не удалось открыть поток изображения zlib (%v)"},
	msgBMPSize:        {"cannot read BMP size (%v)", "не удалось прочитать размер BMP (%v)"},
	msgBMPLength:      {"invalid BMP length (%d bytes)", "недопустимая длина BMP (%d байт)"},
	msgBMPDecode:      {"cannot decompress BMP (%v)", "ошибка распаковки BMP (%v)"},
	msgBMPStream:      {"incorrect BMP size or damaged zlib stream", "неверный размер BMP или повреждённый поток zlib"},
	msgBMPLayout:      {"invalid or unsupported BMP header, palette or pixel data", "повреждённые или неподдерживаемые данные BMP (заголовок, палитра или пиксели)"},
	msgBMPFormat:      {"expected BMP, got an unknown image format", "вместо BMP обнаружено изображение неизвестного формата"},
	msgBMPBounds:      {"invalid BMP dimensions (%d × %d)", "недопустимый размер BMP (%d × %d)"},
	msgObjects:        {"cannot read %d objects", "невозможно прочитать %d объектов"},
	msgDepth:          {"object count or nesting limit exceeded", "превышено число объектов или уровней вложенности"},
	msgUnsupported:    {"unsupported object type %02X", "неподдерживаемый тип объекта %02X"},
	msgGroupItems:     {"group items", "элементов группы"},
	msgVertices:       {"vertices", "вершин"},
	msgTooFewVertices: {"too few vertices", "недостаточно вершин"},
	msgTextLines:      {"text lines", "строк текста"},
	msgLinesShort:     {"not enough data for %d lines", "не хватает данных для %d строк"},
	msgSheetSize:      {"invalid sheet dimensions %d × %d mm or grid spacing %d", "недопустимые размеры листа %d × %d мм или шаг сетки %d"},
	msgSheetObjects:   {"objects on sheet", "объектов на листе"},
	msgFooter:         {"unrecognised sheet footer", "неизвестный формат окончания листа"},
	msgFooterLength:   {"unexpected sheet footer length (%d bytes)", "неизвестная длина окончания листа (%d байт)"},
	msgNextSheet:      {"cannot find the next sheet header", "не удалось найти заголовок следующего листа"},
	msgFileSize:       {"0x0: file size exceeds %d MiB", "0x0: размер файла больше %d МиБ"},
	msgSignature:      {"0x0: expected a file with the SPLAN80 or SPLAN70 signature", "0x0: ожидался файл с сигнатурой SPLAN80 или SPLAN70"},
	msgHTMLPage:       {"0x0: saved web page (HTML). Download the original .spl7 or .spl8 file. On GitHub, use Download raw file.", "0x0: сохранена HTML-страница. Скачайте сам файл .spl7 или .spl8. На GitHub нажмите Download raw file."},
	msgLFSPointer:     {"0x0: Git LFS pointer. Download the original drawing or run git lfs pull in your local repository.", "0x0: указатель Git LFS. Скачайте саму схему или выполните git lfs pull в локальном репозитории."},
	msgSheets:         {"sheets", "листов"},
	msgNoSheets:       {"the file contains no sheets", "в файле нет листов"},
	msgReadError:      {"Sheet %d, %w", "лист %d, %w"},
	msgLangFlag:       {"Interface language", "Язык интерфейса"},
	msgBadLanguage:    {"Invalid language. Use --lang en or --lang ru.", "Укажите язык с помощью --lang en или --lang ru."},
	msgOptionOrder:    {"Unexpected argument %s. Put options first. For names starting with a dash, put -- before the list of paths.", "Лишний аргумент %s. Указывайте параметры перед файлами. Для имён с дефисом в начале поставьте -- перед списком путей."},
	msgOptions:        {"Invalid command-line options.", "Неверные параметры командной строки."},
	msgHelpFlag:       {"Show this help", "Показать справку"},
	msgWinUsage:       {"Drop .spl8 or .spl7 files onto the application icon or double-click it to choose drawings.", "Перетащите файлы .spl8 или .spl7 на значок программы или запустите её двойным щелчком."},
	msgUsage:          {"%s [options] <file.spl8 | file.spl7 | folder> …", "%s [параметры] <файл.spl8 | файл.spl7 | папка> …"},
	msgUsageHint:      {"Put options before paths. By default, output goes next to each source file.", "Указывайте параметры перед путями. По умолчанию результат сохраняется рядом с исходным файлом."},
	msgFolderArg:      {"folder", "папка"},
	msgNoPath:         {"File or folder not found: %s", "Файл или папка не найдены: %s"},
	msgDenied:         {"Access denied: %s", "Нет доступа: %s"},
}
