# -*- coding: utf-8 -*-
"""Generate EXPERIMENT-4.docx: cluster-calibrated threshold 0.26 + new tests."""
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
OUT = ROOT / "EXPERIMENT-5.docx"
FONT = "Times New Roman"
SIZE = Pt(14)
J = WD_ALIGN_PARAGRAPH.JUSTIFY
C = WD_ALIGN_PARAGRAPH.CENTER


def sr(run, bold=False, italic=False):
    run.font.name = FONT
    run.font.size = SIZE
    run.bold = bold
    run.italic = italic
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


def table(headers, rows):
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


doc = Document()
s = doc.sections[0]
s.page_width = Cm(21)
s.page_height = Cm(29.7)
s.top_margin = Cm(2)
s.bottom_margin = Cm(2)
s.left_margin = Cm(2)
s.right_margin = Cm(1.5)

for name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Title"):
    try:
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = SIZE
    except KeyError:
        pass

p("", indent=False, sa=40)
p("ЭКСПЕРИМЕНТАЛЬНАЯ ЧАСТЬ", bold=True, align=C, indent=False, sa=12)
p("Калибровка порога по кластеризации и новые доказательные тесты",
  bold=True, align=C, indent=False, sa=16)
p("Обновлённая версия отчёта: данные 100 benign и 57 heap-leak, "
  "порог 0.26, полный прогон пакета NEWTESTS", align=C, italic=True,
  indent=False, sa=45)
p("Версия документа: 15.12.2026", align=C, indent=False, sa=4)
p("Порог 0.26 получен кластеризацией (GMM/KDE), а не ручным выбором 0.6.",
  align=C, indent=False, sa=4)
p("Документ является актуальной заменой EXPERIMENT-3.docx (промежуточный "
  "порог 0.60) и EXPERIMENT-4.docx (добавлены полный прогон NEWTESTS и рис. 2).",
  align=C, indent=False, sa=4)
doc.add_page_break()

h("0. Главное")
p("Порог 0.60, который я предложил ранее, действительно не следует из данных: "
  "он был выбран по середине benign-разрыва, а не алгоритмом кластеризации. "
  "После проверки на 100 benign и 57 heap-сценариях кластеризация даёт "
  "существенно более низкую границу.")
p("На 1D-признаке S_ref (benign + heap-leak, 157 точек) результаты такие: "
  "K-means — 0.339, GMM — 0.260, Otsu — 0.354, KDE-минимум плотности — "
  "0.25–0.26. Устойчивая граница K-means по bootstrap: 0.300–0.359. "
  "GMM-граница менее устойчива (широкий bootstrap), но KDE independently "
  "даёт тот же диапазон 0.25–0.26. Поэтому рабочий кластерный порог — "
  "0.26, а не 0.60.")
table(["Показатель", "Порог 0.26", "Комментарий"],
      [
          ["Benign FP", "2/100", "BENIGN_012 и BENIGN_058"],
          ["FPR / p_U", "2.0% / 0.0616", "верхняя 95% граница 6.16%"],
          ["Heap leak", "50/57", "p_L=0.7817 (механически)"],
          ["Новых heap vs 0.70", "+27", "на уже просмотренном корпусе"],
          ["Новых heap vs 0.60", "+16", "порог 0.60 — промежуточный"],
      ])
p("Это по-прежнему не независимая TPR: порог найден на тех же данных. "
  "Поэтому был подготовлен отдельный пакет из 10 новых сценариев и полностью "
  "прогнан с порогом 0.26. Результат: 8/10 верных, 2 ошибки — ложное "
  "срабатывание на NT_BENIGN_FILL (S_ref=0.7965) и пропуск медленной утечки "
  "NT_LEAK_SLOW (S_ref=0.2038); подробности в разделе 5.")

h("1. Кластеризация: как получен порог")
p("Данные: 100 benign и 57 heap-leak, x = S_ref. Классы при кластеризации "
  "не использовались; они использованы только для оценки качества уже "
  "полученной границы. Метрики: TP/FP считаются после exposure gate 1200 с.")
table(["Метод", "Порог", "TP/57", "FP/100", "FPR", "Balanced acc"],
      [
          ["K-means (k=2)", "0.339", "46", "2", "2%", "0.894"],
          ["GMM (2 компоненты)", "0.260", "50", "2", "2%", "0.929"],
          ["Otsu", "0.354", "46", "2", "2%", "0.894"],
          ["KDE valley", "0.25–0.26", "50", "2", "2%", "0.929"],
          ["Ручной 0.60", "0.600", "34", "1", "1%", "0.793"],
          ["Ручной 0.70", "0.700", "23", "1", "1%", "0.697"],
      ])
p("K-means предполагает примерно равные сферические кластеры; в 1D это "
  "означает равную дисперсию. У benign дисперсия маленькая, у leak — "
  "большая, поэтому GMM и KDE лучше описывают форму распределения. "
  "K-means даёт 0.339 и тоже устойчив (bootstrap 0.300–0.359), но при том "
  "же FP=2/100 ловит на 4 сценария меньше, чем GMM/KDE. Поэтому выбран "
  "GMM/KDE-порог 0.26; 0.18 на фактических данных не воспроизводится.")
p("Bootstrap GMM-порога широкий (примерно −0.002…0.531), поэтому 0.26 "
  "нельзя называть «точной константой»; это область перехода. KDE при "
  "bandwidth 0.02–0.08 даёт минимум 0.25–0.26, что и поддерживает выбор. "
  "Порог 0.26 нужно проверить на новых данных, а не считать доказанным.")

h("2. Чувствительность к порогу 0.05–0.70")
p("Benign: FP и p_U для positive-only; leak: heap-домен 57, gate 1200. "
  "Строка 0.26 — кластерный порог; остальные — сетка для сравнения.")
table(["Порог", "benign FP", "FPR", "p_U", "heap k/57", "p_L", "новых vs 0.70"],
      [
          ["0.05", "7/100", "7%", "0.1275", "55/57", "0.8244", "+32"],
          ["0.10", "4/100", "4%", "0.0892", "53/57", "0.7817", "+30"],
          ["0.15", "4/100", "4%", "0.0892", "53/57", "0.7817", "+30"],
          ["0.20", "3/100", "3%", "0.0757", "52/57", "0.8244", "+29"],
          ["0.25", "2/100", "2%", "0.0616", "50/57", "0.7817", "+27"],
          ["0.26", "2/100", "2%", "0.0616", "50/57", "0.7817", "+27"],
          ["0.30", "2/100", "2%", "0.0616", "49/57", "0.7610", "+26"],
          ["0.35", "2/100", "2%", "0.0616", "46/57", "0.7008", "+23"],
          ["0.40", "1/100", "1%", "0.0466", "42/57", "0.6241", "+19"],
          ["0.45", "1/100", "1%", "0.0466", "40/57", "0.5869", "+17"],
          ["0.50", "1/100", "1%", "0.0466", "37/57", "0.5322", "+14"],
          ["0.55", "1/100", "1%", "0.0466", "35/57", "0.4966", "+12"],
          ["0.60", "1/100", "1%", "0.0466", "34/57", "0.4789", "+11"],
          ["0.65", "1/100", "1%", "0.0466", "30/57", "0.4098", "+7"],
          ["0.70", "1/100", "1%", "0.0466", "23/57", "0.2938", "0"],
      ])
p("При positive-only FP не меняется в диапазоне 0.40–0.70: положительные "
  "benign имеют S_ref 0.381 (BENIGN_058) и 0.8206 (BENIGN_012), между ними "
  "точек нет. Это не доказательство безопасности 0.60 или 0.40 — это "
  "пробел в benign-корпусе. Кластеризация ставит границу 0.26 ниже 0.381, "
  "поэтому BENIGN_058 попадает в высокий кластер и даёт второй FP.")

img = ROOT / "reports/v10/THRESHOLD-CLOUD.png"
if img.exists():
    x = doc.add_paragraph()
    x.alignment = C
    x.add_run().add_picture(str(img), width=Cm(17.2))
    p("Рис. 1. Два облака S_ref; сплошная линия — 0.26 (GMM/KDE), "
      "пунктир — K-means 0.339, серая — старый 0.70.", italic=True, indent=False)

h("3. Отрицательные тренды и BENIGN_039")
p("BENIGN_039 — benign_reference (SoftReference release): S_ref=-0.6935, "
  "bH=-0.1007 МиБ/с, n=22, tObs≈1578 с. Full GC ряд растёт 153→280→367→409 "
  "МиБ, затем падает до ~6.4 МиБ. Это освобождение, а не утечка.")
p("При positive-only S_heap=max(S,0)=0, поэтому 039 не FP. Но |S_ref|=0.6935: "
  "если проверять |S|, он станет FP при 0.26 (и при 0.60/0.65). BENIGN_018 "
  "(|S|=0.438) добавится при 0.40; BENIGN_098/057 слишком малы. Значит, "
  "порог 0.26 допустим только при positive-only и явном `max(S,0)`; "
  "никакого порога по модулю быть не должно.")
p("Другие отрицательные тренды: BENIGN_018 −0.438, BENIGN_098 −0.081, "
  "BENIGN_057 −0.031. Они не являются FP при positive-only; 018 становится "
  "FP только при |S| и пороге ≤0.40. Это цена неправильной семантики, а не "
  "цена 0.26.")

h("4. Новый пакет NEWTESTS")
p("Создан отдельный пакет newtests/ (10 сценариев), не входящий в 84+100. "
  "Он проверяет именно область вокруг 0.26 и коварные benign-ситуации.")
table(["ID", "Тип", "Что проверяет"],
      [
          ["NT_LEAK_DELAYED", "leak", "утечка с задержкой 600 с"],
          ["NT_LEAK_SLOW", "leak", "очень медленный линейный рост"],
          ["NT_LEAK_SAWTOOTH", "leak", "рост с частичным сбросом"],
          ["NT_LEAK_BURSTY", "leak", "bursty-утечка"],
          ["NT_LEAK_ACCEL", "leak", "ускоряющийся рост"],
          ["NT_BENIGN_FILL", "benign", "заполнение до 220 MiB и плато"],
          ["NT_BENIGN_SOFT", "benign", "SoftReference-release"],
          ["NT_BENIGN_LOAD", "benign", "временный рост 300 с"],
          ["NT_BENIGN_RING", "benign", "bounded ring"],
          ["NT_BENIGN_CHURN", "benign", "churn без удержания"],
      ])
p("Калиброванный профиль: newtests/params_v10a_026.json "
  "(g1Mode=V10A, tTrigger=0.26, tObsValidMin=1200). Запуск: "
  ".\\newtests\\run_newtests.ps1; анализ: newtests/analyze_newtests.py. "
  "Анализатор считает TP/FP/TN/FN по ground truth пакета, а не только "
  "печатает вердикты.")
p("Пакет отдельный от корпуса 84+100: порог 0.26 на нём не подбирался. "
  "Однако он не является внешней независимой репликацией — сценарии "
  "подготовлены после калибровки. Это контрольный набор, результаты которого "
  "не должны использоваться для подгонки 0.26 задним числом.")

h("5. Полный прогон NEWTESTS с порогом 0.26")
p("Пакет прогнан одним параллельным батчем newtests_full: 10 сценариев, "
  "профиль 512m, длительность 1800 с и idle 620 с. Все 10/10 завершились OK, "
  "без OOM; G1=VALID и exposure=VALID у всех. Ниже — вердикты и ошибки "
  "относительно ground truth пакета.")
table(["ID", "Ожидание", "Вердикт", "S_ref", "tObs", "n", "Итог"],
      [
          ["NT_BENIGN_CHURN", "benign", "NO_INDICATION", "0.0031", "1578", "14", "OK"],
          ["NT_BENIGN_FILL", "benign", "POTENTIAL_LEAK", "0.7965", "1576", "14", "FP"],
          ["NT_BENIGN_LOAD", "benign", "NO_INDICATION", "0.0031", "1577", "14", "OK"],
          ["NT_BENIGN_RING", "benign", "NO_INDICATION", "0.0025", "1575", "14", "OK"],
          ["NT_BENIGN_SOFT", "benign", "NO_INDICATION", "0.0026", "1455", "14", "OK"],
          ["NT_LEAK_ACCEL", "leak", "POTENTIAL_LEAK", "0.7666", "1576", "14", "OK"],
          ["NT_LEAK_BURSTY", "leak", "POTENTIAL_LEAK", "0.4903", "1577", "14", "OK"],
          ["NT_LEAK_DELAYED", "leak", "POTENTIAL_LEAK", "0.7689", "1578", "14", "OK"],
          ["NT_LEAK_SAWTOOTH", "leak", "POTENTIAL_LEAK", "0.5972", "1455", "13", "OK"],
          ["NT_LEAK_SLOW", "leak", "NO_INDICATION", "0.2038", "1578", "14", "FN"],
      ])
p("Итог: TP=4, FP=1, TN=4, FN=1 — 2 ошибки из 10. TPR=4/5=0.80, "
  "FPR=1/5=0.20. Точные границы Клоппера–Пирсона для такого малого набора "
  "широкие: p_L(4/5)=0.3426, p_U(1/5)=0.6574. При объединении со старым "
  "корпусом описательно получаем benign FP 3/105 (p_U=0.0722) и heap 54/62 "
  "(p_L=0.7792); это смешанная оценка, а не независимая TPR.")
p("Обе ошибки содержательны. FP NT_BENIGN_FILL — ограниченный кеш: heap "
  "быстро растёт примерно до 220 MiB и выходит на плато; по S_ref это "
  "неотличимо от сильной утечки на окне 1800 с. FN NT_LEAK_SLOW — очень "
  "медленная утечка с S_ref=0.2038 ниже границы 0.26. Это реальные границы "
  "метода: порог 0.26 не решает проблему «заполнение + плато» и пропускает "
  "слишком медленный рост. Подбирать порог под эти 10 результатов нельзя — "
  "потребуется новый независимый набор.")
img2 = ROOT / "reports/v10/THRESHOLD-CLOUD-NEWTESTS.png"
if img2.exists():
    x = doc.add_paragraph()
    x.alignment = C
    x.add_run().add_picture(str(img2), width=Cm(17.2))
    p("Рис. 2. Все старые и новые точки: old benign (n=100) и old heap-leak "
      "(n=57) — синие и красные кружки; new benign (n=5) и new leak (n=5) — "
      "фиолетовые квадраты и оранжевые треугольники, вынесенные к краям по "
      "вертикали для видимости. Линии: 0.26 (GMM/KDE), 0.339 (K-means), "
      "0.70 (старый ручной).", italic=True, indent=False)

h("6. Что это доказывает и чего не доказывает")
p("Доказывает: на текущем корпусе кластерная граница около 0.26 отделяет "
  "50/57 heap-утечек при 2/100 benign FP; K-means 0.339 и Otsu 0.354 дают "
  "46/57 при том же FP. Ручной 0.60 не следует из данных. На отдельном "
  "контрольном пакете 0.26 дал 8/10 верных: поймал delayed, sawtooth, "
  "bursty и ускоряющуюся утечку, отклонил 4 из 5 benign.")
p("Не доказывает: независимую TPR, переносимость на новые приложения, "
  "безопасность 0.26 на benign с S_ref 0.4–0.7. Benign-корпус имеет пробел "
  "0.381–0.821; GMM-порог нестабилен по bootstrap; контрольный пакет мал "
  "(5+5) и выявил два конкретных отказа — bounded-fill FP при 0.7965 и "
  "slow-leak FN при 0.2038.")
p("Порог 0.26 остаётся кластерно выведенным рабочим кандидатом, а не "
  "доказанной универсальной константой. Дальнейшее улучшение должно "
  "устранять причины ошибок (семантика плато/ограниченного кеша и "
  "чувствительность к медленному росту), а не подгонять 0.26 под уже "
  "увиденные 10 сценариев.")

for para in doc.paragraphs:
    for r in para.runs:
        sr(r, bold=bool(r.bold), italic=bool(r.italic))
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                for r in para.runs:
                    sr(r, bold=bool(r.bold), italic=bool(r.italic))

doc.core_properties.title = "Экспериментальная часть — кластерный порог 0.26"
doc.core_properties.subject = "K-means/GMM/KDE, 0.26, NEWTESTS"
doc.save(OUT)
print(OUT)
