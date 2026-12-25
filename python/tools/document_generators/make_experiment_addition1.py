# -*- coding: utf-8 -*-
"""Build EXPERIMENT-PRE-FINAL-ADDITION-1.docx: new section 15 on controlling-stake."""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
OUT = ROOT / "EXPERIMENT-PRE-FINAL-ADDITION-1.docx"
DATA = json.loads((ROOT / "reports/v10/CONTROLLING-STAKE-RESULTS.json").read_text(encoding="utf-8"))
ROWS = DATA["rows"]
SUM = DATA["summary"]
IMG = ROOT / "reports/v10/THRESHOLD-CLOUD-CONTROLLING-STAKE.png"
FONT = "Times New Roman"
SIZE = Pt(14)
J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER


def sr(run, bold=False, italic=False):
    run.font.name = FONT
    run.font.size = SIZE
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)


def p(text="", bold=False, italic=False, align=J, indent=True, sa=6, sb=0, keep=False):
    x = doc.add_paragraph()
    x.paragraph_format.alignment = align
    x.paragraph_format.space_before = Pt(sb)
    x.paragraph_format.space_after = Pt(sa)
    x.paragraph_format.line_spacing = 1.15
    x.paragraph_format.keep_with_next = keep
    if indent:
        x.paragraph_format.first_line_indent = Cm(1.0)
    if text:
        sr(x.add_run(text), bold=bold, italic=italic)
    return x


def h(text, level=1):
    x = doc.add_heading(level=level)
    x.paragraph_format.alignment = J
    x.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    x.paragraph_format.space_after = Pt(4)
    x.paragraph_format.keep_with_next = True
    sr(x.add_run(text), bold=True)
    return x


def table(headers, rows, caption=None):
    if caption:
        p(caption, bold=True, align=C, indent=False, sa=2, keep=True)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, v in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        x = cell.paragraphs[0]
        x.alignment = C
        sr(x.add_run(v), bold=True)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "D9E2F3")
        cell._tc.get_or_add_tcPr().append(shd)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            x = cells[i].paragraphs[0]
            x.alignment = C
            sr(x.add_run(str(v)))
    p("", indent=False, sa=4)
    return t


def add_page_number(paragraph):
    paragraph.alignment = C
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    sr(run)


doc = Document()
s = doc.sections[0]
s.page_width = Cm(21)
s.page_height = Cm(29.7)
s.top_margin = Cm(2)
s.bottom_margin = Cm(2)
s.left_margin = Cm(2)
s.right_margin = Cm(1.5)
for name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Title", "Footer"):
    try:
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = SIZE
    except KeyError:
        pass
add_page_number(s.footer.paragraphs[0])

p("ДОПОЛНЕНИЕ 1 к EXPERIMENT-PRE-FINAL.docx", bold=True, align=C, indent=False, sa=4)
p("Новый раздел 15: контрольный пакет controlling-stake, полный прогон и проверка порога 0.26",
  italic=True, align=C, indent=False, sa=4)
p("Версия документа: 16.12.2026", align=C, indent=False, sa=10)

h("15. Контрольный пакет controlling-stake: полный прогон и проверка порога 0.26")
p("Пакет controlling-stake создан как отдельный посткалибровочный контрольный набор: "
  "25 сценариев с утечками памяти (CS_LEAK_01…CS_LEAK_25) и 25 benign-сценариев "
  "(CS_BENIGN_01…CS_BENIGN_25), не входящих в корпус 84+100 и в NEWTESTS. "
  "Java-реализация — пакет apps.controlling_stake (50 entrypoint-классов, общий "
  "CSMechanism и CSScenario); метаданные — controlling-stake/manifest.json, "
  "README.md, CALIBRATION.md; используемый профиль — params_v10a_026.json "
  "(g1Mode=V10A, tTrigger=0.26, tObsValidMin=1200, tDurFix=1800). Порог 0.26 "
  "и логика детектора в ходе этой работы не изменялись.")
p("Важно для интерпретации: пакет не является внешней независимой валидацией "
  "в строгом смысле — он подготовлен после того, как порог 0.26 был выведен на "
  "старом корпусе. Это стресс-тест устойчивости порога на новых данных и новых "
  "точках S_ref.")

p("Аудит подготовки до прогона. ", bold=True, indent=True, sa=2, keep=True)
p("Проверка файлов subagent'а показала, что эмпирической калибровки до запуска "
  "фактически не было. В controlling-stake/CALIBRATION.md все измеренные поля "
  "(S_ref_measured, tObs, nGc, G1/exposure, OOM) стояли как NOT_RUN; в manifest.json "
  "у всех 50 сценариев статус калибровки был NOT_RUN, S_ref_measured=null. "
  "Вместо измерений использовалась только аналитическая оценка по модели "
  "retained bytes: 41 из 50 сценариев помечены fitted=true (то есть их payload, "
  "rps, cap/TTL/окно подбирались формулой под диапазон около 0.26), 9 оставлены "
  "natural. Короткие smoke-прогоны (89.7 с и 20.1 с) имели 0 точек Full GC After GC "
  "и не давали валидного S_ref или exposure, то есть также не были калибровкой. "
  "Следовательно, строго говоря, до полного прогона пакет не был откалиброван "
  "эмпирически; данный полный прогон является первым фактическим измерением S_ref.")
p("Расчётные оценки до прогона оказались неточными: для 45 сценариев с численной "
  "оценкой средняя абсолютная ошибка относительно измеренного S_ref составила "
  f"{SUM['design_estimate_mae']:.4f}; максимальная ошибка — "
  f"{SUM['design_estimate_max_error']['scenario']}: оценка "
  f"{SUM['design_estimate_max_error']['estimated']:.4f} при измеренном "
  f"{SUM['design_estimate_max_error']['measured']:.4f} "
  f"(+{SUM['design_estimate_max_error']['abs_error']:.4f}). Это подтверждает, "
  "что аналитическая модель не заменяет эмпирическую калибровку.")

p("Оценка отличия сценариев от существующих (до прогона). ", bold=True, indent=True, sa=2, keep=True)
p("По коду и структуре 50 сценариев действительно различаются между собой: "
  "25 leak-ветвей реализуют разные графы удержания (цепочки версий, архивы "
  "исключений, CompletableFuture-колбэки, кэши планов, identity-map, сегменты, "
  "локали, графы изображений/adjacency, протокольные кадры, маршруты, правила, "
  "колоночные векторы, audit chain, callback-регистрации, fingerprints, tenant-"
  "атрибуты, фрагменты документов, AST, ByteBuffer-views, serializer plans, "
  "retry-состояние, blobs), а 25 benign-ветвей — разные ограниченные политики "
  "(бюджет кэша, две эпохи, замена checkpoint, TTL, пул lease, двойной буфер, "
  "flush, tenant-бюджет, dedup-эпоха, scratch/reuse, кольцо, weak-ссылки, "
  "фиксированная кардинальность, histogram, coalescing, rolling window).")
p("Однако по общей природе это в основном не принципиально новые классы задач, "
  "а новые обёртки/комбинации уже известных семейств: большинство leak-сценариев "
  "сводится к «каждый запрос добавляет объект в коллекцию без удаления» "
  "(unbounded growth / retention), а benign — к тем же ограниченным кэшам, TTL, "
  "эпохам, пулам, очередям, кольцам и слабым ссылкам, которые уже были в старых "
  "benign и NEWTESTS. Все 50 сценариев используют один общий CSMechanism, один "
  "цикл запросов, один профиль нагрузки и одинаковую схему аллокации payload; "
  "кроме того, 41 из 50 сценариев формульно подогнан под целевую зону около 0.26 "
  "(у многих одинаковая расчётная оценка около 0.2669). Поэтому визуально и по "
  "семействам это скорее «новые структурные варианты известных механизмов, "
  "сдвинутые в серую зону порога», а не полностью новая природа утечек/benign. "
  "Именно как стресс-тест границы 0.26 пакет полезен; как доказательство "
  "естественного разнообразия — ограничен.")

p("Полный прогон. ", bold=True, indent=True, sa=2, keep=True)
p("Из-за ограничения хоста (не более 13 параллельных JVM) все 50 сценариев "
  "прогнаны четырьмя последовательными волнами: 13 leak (CS_LEAK_01…13), "
  "12 leak (CS_LEAK_14…25), 13 benign (CS_BENIGN_01…13), 12 benign "
  "(CS_BENIGN_14…25). Профиль: -Xmx512m, 620 с прогрев + 1800 с запись, "
  "g1Mode=V10A, tTrigger=0.26, tObsValidMin=1200. Каждая волна заняла около "
  "2430 с (~40,5 мин), суммарное время полного прогона — около 2 ч 42 мин.")
p("Все 50/50 прогонов завершились exit=0 с сохранённым bundle.json: OOM — 0, "
  "safety_stop — 0, request_errors≠0 — 0; G1=VALID у 50/50, exposure=VALID у "
  "50/50; tObs изменялся от "
  f"{SUM['validity']['tObs_min']:.1f} до {SUM['validity']['tObs_max']:.1f} с, "
  f"nGc — от {SUM['validity']['nGc_min']} до {SUM['validity']['nGc_max']}, "
  "длительность записи 1798–1800 с. По стендовым и G1/exposure критериям все "
  "50 прогонов валидны. Отдельно DetectorCli во всех прогонах фиксирует "
  "configProblems=THRESHOLD_RANGE_INVALID:Tg>=Ttrigger, потому что в "
  "params_v10a_026.json переопределён tTrigger=0.26, а tG остался по умолчанию "
  "0.5; это предупреждение валидатора конфигурации (аналогично NEWTESTS) не "
  "меняет расчёт G1, S_ref и вердикт H_heap, но из-за него analyze_package.py "
  "формально ставит bundle_validity=CHECK всем строкам.")

table(["", "Факт: leak (25)", "Факт: benign (25)"], [
    ["Вердикт positive (S_ref ≥ 0.26)", f"TP = {SUM['tp']}", f"FP = {SUM['fp']}"],
    ["Вердикт negative (S_ref < 0.26)", f"FN = {SUM['fn']}", f"TN = {SUM['tn']}"],
], "Таблица 15.1. Confusion matrix controlling-stake при пороге 0.26 (gate 1200 с)")
p(f"Итог при пороге 0.26: TPR = {SUM['tp']}/25 = {SUM['tpr']:.2f}; "
  f"FPR = {SUM['fp']}/25 = {SUM['fpr']:.2f}; accuracy = "
  f"{(SUM['tp'] + SUM['tn'])}/50 = {SUM['accuracy']:.2f}; "
  f"balanced accuracy = {SUM['balanced_accuracy']:.2f}. Точные границы "
  f"Клоппера–Пирсона: p_L({SUM['tp']}/25) = {SUM['p_L_leak']:.4f}; "
  f"p_U({SUM['fp']}/25) = {SUM['p_U_benign']:.4f}.")
p("Распределения S_ref: у leak среднее "
  f"{SUM['leak_S_ref']['mean']:.4f}, медиана {SUM['leak_S_ref']['median']:.4f}, "
  f"диапазон {SUM['leak_S_ref']['min']:.4f}–{SUM['leak_S_ref']['max']:.4f}; "
  "у benign среднее "
  f"{SUM['benign_S_ref']['mean']:.4f}, медиана {SUM['benign_S_ref']['median']:.4f}, "
  f"диапазон {SUM['benign_S_ref']['min']:.4f}–{SUM['benign_S_ref']['max']:.4f}. "
  "Ключевой факт: benign и leak массово перекрываются в области примерно "
  "0,27–0,41, поэтому ни повышение, ни понижение порога не даёт чистого "
  "разделения.")

for kind, title, cap in [
    ("leak", "leak", "Таблица 15.2. Все 25 leak-сценариев controlling-stake"),
    ("benign", "benign", "Таблица 15.3. Все 25 benign-сценариев controlling-stake"),
]:
    rows = [r for r in ROWS if r["type"] == kind]
    rows.sort(key=lambda r: r["scenario_id"])
    trs = []
    for r in rows:
        est = r["S_ref_estimate_design_only"]
        outcome = ("TP" if r["verdict"] in ("POTENTIAL_LEAK", "HIGH_SUSPICION")
                   else "FN") if kind == "leak" else (
                   "FP" if r["verdict"] in ("POTENTIAL_LEAK", "HIGH_SUSPICION")
                   else "TN")
        trs.append([
            r["scenario_id"],
            f"{r['S_ref_measured']:.4f}",
            "—" if est is None else f"{est:.4f}",
            r["verdict"],
            outcome,
            "да" if r["fitted"] else "нет",
        ])
    table(["Сценарий", "S_ref измеренный", "Оценка до прогона", "Вердикт",
           "Итог", "Fitted"], trs, cap)

p("Ключевые наблюдения. ", bold=True, indent=True, sa=2, keep=True)
p("1. Ложные срабатывания (FP) на benign: 19 из 25 (76%). Среди них "
  "CS_BENIGN_19 (S_ref=0.4145), CS_BENIGN_17 (0.3787), CS_BENIGN_13 (0.3705), "
  "CS_BENIGN_04 (0.3062), CS_BENIGN_01 (0.3037) и другие. Это ограниченные "
  "кэши/TTL/эпохи/пулы, которые в пределах 1800-секундного окна ещё растут к "
  "своему бюджету или не успевают сработать по TTL/окну, поэтому детектор "
  "видит положительный тренд и относит их к POTENTIAL_LEAK.")
p("2. Пропуски (FN) на leak: 4 из 25 (16%) — CS_LEAK_21 (S_ref=0.0628), "
  "CS_LEAK_22 (0.1284), CS_LEAK_23 (0.0973) и CS_LEAK_25 (0.1402). Это "
  "естественные (fitted=false) медленные утечки ниже порога 0.26; они не "
  "подгонялись под серую зону и остались в области низкой чувствительности.")
p("3. Разбиение fitted/natural объясняет результат: все 21 TP и 19 FP "
  "относятся к fitted-сценариям, тогда как 4 natural leak дали FN, а 5 natural "
  "benign — TN (вместе с одним fitted TN CS_BENIGN_05 это 6 TN). Иными словами, "
  "на подогнанных под границу сценариях 0.26 не разделяет классы, а на "
  "естественных — просто ничего не ловит из leak. Это прямое свидетельство "
  "переобучения/неустойчивости порога 0.26 на новых данных.")
p("4. Объединённая описательная оценка со старым корпусом и NEWTESTS: heap-leak "
  "(50 + 4 + 21)/(57 + 5 + 25) = 75/87, p_L=0.7861; benign FP "
  "(2 + 1 + 19)/(100 + 5 + 25) = 22/130, p_U=0.2328. Это смешанная "
  "описательная величина по разным наборам, а не независимая TPR/FPR; "
  "controlling-stake специально концентрировался около границы, поэтому его "
  "нельзя подставлять как оценку распространённости ошибок в продакшене.")

if IMG.exists():
    x = doc.add_paragraph()
    x.alignment = C
    x.paragraph_format.space_before = Pt(4)
    x.paragraph_format.space_after = Pt(2)
    x.add_run().add_picture(str(IMG), width=Cm(17.2))
    p("Рис. 15.1. Все точки: old benign (n=100), old heap-leak (n=57), "
      "NEWTESTS (5 leak + 5 benign) и controlling-stake (25 leak + 25 benign). "
      "Группы разнесены по вертикальным полосам (jitter); сплошная линия — "
      "порог 0.26, пунктир — K-means 0.339, серая — старый ручной 0.70. "
      "Видно перекрытие controlling-stake benign и leak около 0.26–0.41.",
      italic=True, align=C, indent=False, sa=8)

p("Вывод. ", bold=True, indent=True, sa=2, keep=True)
p("Порог 0.26 на новом контрольном пакете не подтвердился как устойчивый "
  "разделитель: accuracy 54%, FPR 76%, TPR 84%, 19 FP и 4 FN из 50. "
  "Причины — перекрытие распределений benign и leak в области 0.27–0.41 "
  "(особенно у сценариев, подогнанных к границе), неспособность одного "
  "показателя S_ref отличить ограниченный рост с плато/TTL от медленной "
  "утечки в пределах окна 1800 с, а также низкая чувствительность к естественным "
  "медленным утечкам. Следовательно, результат 50/57 и 2/100 на старом корпусе "
  "не переносится автоматически на новые данные: порог 0.26 следует считать "
  "переобученным/неустойчивым, а для дальнейшей работы нужны либо новый "
  "независимый несмещённый набор и новая модель разделения (учёт плато/ёмкости, "
  "TTL/горизонта, скорости и формы роста), либо явное ограничение области "
  "применимости с пересмотром процедуры калибровки. Подгонять 0.26 под "
  "полученные 50 результатов задним числом нельзя.")

for para in doc.paragraphs:
    for r in para.runs:
        sr(r, bold=bool(r.bold), italic=bool(r.italic))
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                for r in para.runs:
                    sr(r, bold=bool(r.bold), italic=bool(r.italic))
for sec in doc.sections:
    for para in sec.footer.paragraphs:
        for r in para.runs:
            sr(r)

doc.core_properties.title = "Дополнение 1 — controlling-stake, порог 0.26"
doc.core_properties.subject = "Полный прогон 25 leak + 25 benign, TP21 FP19 TN6 FN4"
doc.save(OUT)
print(OUT)
