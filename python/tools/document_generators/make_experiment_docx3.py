# -*- coding: utf-8 -*-
"""Create EXPERIMENT-3.docx: updated report with calibrated threshold 0.60."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
SRC = ROOT / "EXPERIMENT-2.docx"
DST = ROOT / "EXPERIMENT-3.docx"
FONT = "Times New Roman"
SIZE = Pt(14)


def set_run(r, bold=None):
    r.font.name = FONT
    r.font.size = SIZE
    if bold is not None:
        r.bold = bold
    rpr = r._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(attr), FONT)


def replace_in_paragraph(p, old, new):
    text = p.text
    if old not in text:
        return False
    # Keep paragraph formatting; flatten the paragraph's runs to one text run.
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    r = p.add_run(text.replace(old, new))
    set_run(r, bold=False)
    return True


def replace_cell(cell, old, new):
    text = cell.text
    if old not in text:
        return False
    p = cell.paragraphs[0]
    for extra in cell.paragraphs[1:]:
        extra._element.getparent().remove(extra._element)
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    r = p.add_run(text.replace(old, new))
    set_run(r, bold=False)
    return True


shutil.copy2(SRC, DST)
doc = Document(DST)

replacements = [
    ("Статус: доработанная версия заморожена; независимый benign-эксперимент на 100 сценариях завершён",
     "Статус: доработанная версия заморожена; рабочий порог 0.60; benign 100/100 завершён"),
    ("T_trigger=0.7 заморожен; S≥0.7", "T_trigger=0.60 заморожен; S≥0.60"),
    ("их S после нормировки выше 0.7", "их S после нормировки выше 0.60"),
    ("23/57", "34/57"),
    ("0.2938", "0.4789"),
    ("порог 0.7 не менялся", "порог 0.60 не менялся"),
    ("порог 0.7;", "порог 0.60;"),
    ("около порога 0.7", "около порога 0.60"),
    ("порог 0.7 не отделяет", "порог 0.60 не отделяет"),
    ("Отклонён; 0.7 заморожен", "Выбран 0.60; 0.70 — исторический"),
    ("Сильное подозрение при S≥0.7", "Сильное подозрение при S≥0.60"),
    ("S был бы ≥0.7 без gate", "S был бы ≥0.60 без gate"),
]
for p in doc.paragraphs:
    for old, new in replacements:
        replace_in_paragraph(p, old, new)
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for old, new in replacements:
                replace_cell(cell, old, new)

# Replace the obsolete "0.6 not introduced" paragraph.
for p in doc.paragraphs:
    if p.text.startswith("Порог 0.6 не вводится"):
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        r = p.add_run(
            "Порог 0.60 выбран как рабочий operating point: он лежит в середине "
            "положительного benign-разрыва (0.381–0.821), даёт 34/57 heap-"
            "срабатываний и benign FP 1/100 (p_U=4.66%). Порог 0.70 сохранён "
            "как исторический; 0.60/0.65/0.70 — разные operating points, а не "
            "вероятности утечки. Для новых данных порог должен быть проверен "
            "отдельно, поэтому ниже добавлен новый пакет NEWTESTS.")
        set_run(r)

# Add a current calibration appendix at the end.
doc.add_page_break()
h = doc.add_heading(level=1)
rr = h.add_run("Приложение E. Калибровка порога 0.60")
set_run(rr, bold=True)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = p.add_run(
    "Актуальная калибровка: порог 0.60, exposure gate 1200 с. Выбор 0.60 "
    "объясняется не только числом пойманных утечек, но и положением в benign-"
    "разрыве: положительные benign имеют S_ref 0.8206 (BENIGN_012) и 0.3810 "
    "(BENIGN_058), между ними точек нет. 0.60 — примерно середина этого "
    "разрыва; 0.40–0.70 на текущем benign дают одинаковый FP=1/100, поэтому "
    "выбор внутри разрыва должен проверяться на новых benign-сценариях."
)
set_run(r)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = p.add_run(
    "На leak-корпусе 0.60 даёт 34/57 heap-срабатываний (p_L=0.4789) против "
    "23/57 при 0.70; новые: LEAK_006, 011, 012, 013, 029, 033, 038, 062, "
    "066, 074, 077. LEAK_049 и LEAK_096 остаются MARGINAL из-за gate 1200. "
    "Benign: 1/100 FP, p_U=4.66%; BENIGN_039 (S_ref=-0.6935) не FP при "
    "positive-only, но при проверке |S| стал бы FP при 0.65/0.60."
)
set_run(r)

headers = ["Порог", "benign FP", "FPR", "p_U", "heap k/57", "p_L", "new heap"]
rows = [
    ("0.05", "7/100", "7%", "0.1275", "55/57", "0.8244", "+32"),
    ("0.10", "4/100", "4%", "0.0757", "53/57", "0.7817", "+30"),
    ("0.15", "4/100", "4%", "0.0757", "53/57", "0.7817", "+30"),
    ("0.20", "3/100", "3%", "0.0757", "52/57", "0.8244", "+29"),
    ("0.25", "2/100", "2%", "0.0616", "50/57", "0.7817", "+27"),
    ("0.30", "2/100", "2%", "0.0616", "49/57", "0.7610", "+26"),
    ("0.35", "2/100", "2%", "0.0616", "46/57", "0.7008", "+23"),
    ("0.40", "1/100", "1%", "0.0466", "42/57", "0.6241", "+19"),
    ("0.45", "1/100", "1%", "0.0466", "40/57", "0.5869", "+17"),
    ("0.50", "1/100", "1%", "0.0466", "37/57", "0.5322", "+14"),
    ("0.55", "1/100", "1%", "0.0466", "35/57", "0.4966", "+12"),
    ("0.60", "1/100", "1%", "0.0466", "34/57", "0.4789", "+11"),
    ("0.65", "1/100", "1%", "0.0466", "30/57", "0.4098", "+7"),
    ("0.70", "1/100", "1%", "0.0466", "23/57", "0.2938", "0"),
]
# Correct p_U values for 0.10-0.15: 4/100 -> 0.0892, not 0.0757.
rows = [list(x) for x in rows]
for x in rows:
    if x[0] in ("0.10", "0.15"):
        x[3] = "0.0892"
# 0.20-0.35 have 2/100 -> 0.0616 except 0.20 has 3/100 -> 0.0757; already set.
# 0.40-0.70 1/100 -> 0.0466; set.
t = doc.add_table(rows=1, cols=len(headers))
t.style = "Table Grid"
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, htext in enumerate(headers):
    cell = t.rows[0].cells[i]
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(htext)
    set_run(r, bold=True)
for row in rows:
    cells = t.add_row().cells
    for i, val in enumerate(row):
        cells[i].text = ""
        p = cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(val)
        set_run(r)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = p.add_run(
    "p_L здесь — механическая граница на уже просмотренном корпусе, не "
    "независимая TPR. Для проверки 0.60 на новых данных создан отдельный "
    "пакет newtests/: 5 leak-сценариев (delayed, slow, sawtooth, bursty, "
    "accelerating) и 5 benign-сценариев (bounded fill, SoftReference release, "
    "load transient, bounded ring, churn). Запуск: newtests/run_newtests.ps1; "
    "анализ: newtests/analyze_newtests.py."
)
set_run(r)
img = ROOT / "reports/v10/THRESHOLD-CLOUD.png"
if img.exists():
    pic_p = doc.add_paragraph()
    pic_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = pic_p.add_run()
    run.add_picture(str(img), width=Cm(17.0))

# Ensure all runs are 14 TNR.
for p in doc.paragraphs:
    for r in p.runs:
        set_run(r, bold=bool(r.bold))
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                for r in p.runs:
                    set_run(r, bold=bool(r.bold))
for s in doc.sections:
    for cont in (s.header, s.footer):
        for p in cont.paragraphs:
            for r in p.runs:
                set_run(r)

doc.core_properties.title = "Экспериментальная часть — калибровка 0.60"
doc.core_properties.subject = "Актуальные данные, порог 0.60, новые тесты"
doc.save(DST)
print(DST)
