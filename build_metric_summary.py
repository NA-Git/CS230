from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_ORIENT
from PIL import Image
from project_paths import FIGURES, REPORTS
from figure_data import allj, au, models, dims, semlabs, summ
from io import BytesIO

doc = Document()
sec = doc.sections[0]
sec.orientation = WD_ORIENT.LANDSCAPE
sec.page_width = Inches(11.7)
sec.page_height = Inches(8.5)
sec.left_margin = sec.right_margin = Inches(0.75)
sec.top_margin = Inches(0.58)
sec.bottom_margin = Inches(0.62)
sec.header_distance = Inches(0.22)
sec.footer_distance = Inches(0.24)
for s in ["Title", "Heading 1", "Normal"]:
    st = doc.styles[s]
    st.font.name = "Georgia" if s != "Normal" else "Arial"
    st.font.size = Pt({"Normal": 11, "Title": 25, "Heading 1": 21}[s])
    st.font.color.rgb = RGBColor.from_string("182C36")
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = 1.08
    for node in st.element.xpath("./w:pPr/w:pBdr"):
        node.getparent().remove(node)


def p(t):
    return doc.add_paragraph(t)


def small(t):
    x = p(t)
    x.runs[0].font.size = Pt(9.5)


def label(t):
    x = p(t)
    x.runs[0].font.size = Pt(10)
    x.runs[0].bold = True
    x.runs[0].font.color.rgb = RGBColor.from_string("006E79")


header = sec.header.paragraphs[0]
a = header.add_run("CS230 PROJECT     /     MONGOLIAN–ENGLISH TRANSLATION")
a.font.name = "Arial"
a.font.size = Pt(8)
a.bold = True
a.font.color.rgb = RGBColor.from_string("006E79")
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
fp = OxmlElement("w:fldSimple")
fp.set(qn("w:instr"), "PAGE")
footer._p.append(fp)
doc.add_heading("Fluency and tone in Mongolian-to-English translation", 0)
p(
    "Two raters evaluated 408 translations of 204 tourism expressions across ten situations. Both rated ChatGPT’s English as more fluent on average. The tone ratings and automatic scores left the model ranking uncertain."
)


def table(rows):
    t = doc.add_table(rows=0, cols=5)
    t.autofit = False
    for k, w in enumerate([3.1, 1.2, 1.2, 1.7, 3.0]):
        t.columns[k].width = Inches(w)
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for k, value in enumerate(row):
            pa = cells[k].paragraphs[0]
            pa.paragraph_format.space_after = Pt(2)
            pa.paragraph_format.space_before = Pt(2)
            if k:
                pa.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            a = pa.add_run(value)
            a.font.size = Pt(10)
            a.bold = i == 0
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "DCE8EA" if i == 0 else ("F1F5F5" if i % 2 == 0 else "FFFFFF"))
            cells[k]._tc.get_or_add_tcPr().append(shade)


headers = ["Metric", "Claude", "ChatGPT", "Difference", "Paired 95% interval"]


def score_row(label, means, diff, limits, decimals):
    def fmt(value, signed=False):
        return format(float(value), ("+" if signed else "") + f".{decimals}f").replace("-", "−")

    return [
        label,
        fmt(means[0]),
        fmt(means[1]),
        fmt(diff, True),
        " to ".join(fmt(v, True) for v in limits),
    ]


label("Automatic evaluation")
auto_rows = []
for key in ["BLEU", "chrF++"]:
    values = [allj["automatic"][m][key] for m in models]
    auto_rows.append(score_row(key, values, values[1] - values[0], au["paired_95pct_CI"][key], 2))
for label_name, entry in zip(semlabs, summ):
    auto_rows.append(
        score_row(
            label_name,
            [entry[m] for m in models],
            entry["ChatGPT_minus_Claude"],
            [entry["lower_95"], entry["upper_95"]],
            5,
        )
    )
table([headers, *auto_rows])
label("Human evaluation on a five-point scale")
human_rows = []
for key in dims:
    means = [allj["dimension_scores"][key][m]["mean_across_rated_items"] for m in models]
    diff = allj["paired_human_differences"][key]["mean_chatgpt_minus_claude"]
    human_rows.append(score_row(key, means, diff, au["paired_95pct_CI"][key], 2))
table([headers, *human_rows])
small(
    "Differences are ChatGPT minus Claude, computed before rounding. Intervals use 5,000 paired bootstrap resamples of source items. One rater gave different overall scores to 44 of 61 identical output pairs, limiting interpretation of the overall ranking."
)
sections = [
    (
        "What the automatic metrics measure",
        "BLEU measures word-sequence overlap. chrF++ combines character and word overlap. BERTScore precision and recall compare contextual representations of candidate and reference words, and F1 combines the two. COMET also uses the Mongolian source.",
        "Every primary interval includes zero. The observed BERTScore F1 difference was −0.00199 and the COMET difference was −0.00167. These scores provide little basis for choosing a model on this sample.",
        1,
        130,
        503,
    ),
    (
        "What the two raters preferred",
        "Fluency measures how naturally the English reads. Adequacy and faithfulness concern how well the meaning is conveyed and preserved. Tone match captures how well the translation retains the speaker’s manner or intent.",
        "For fluency, 102 items tied. Of the other 102, ChatGPT scored higher on 86 (84%). For tone, 143 of 204 tied. A tie means the average paired difference was zero, which can also happen when raters favor different systems.",
        2,
        137,
        544,
    ),
    (
        "How the reference changes the result",
        "The same 204 outputs were scored against each of two English references, then against both together. Paired values are shown in Claude / ChatGPT order.",
        "ChatGPT led BLEU by 1.34 points using Proper_Translation. Claude led by 0.18 using English. Accepting both raised the scores to 39.81 and 39.99. The ordering depends on which wording counts as a match.",
        3,
        145,
        533,
    ),
    (
        "How the raters used the scale",
        "The color bands show the proportion of scores at each level from 1 to 5. O and U are the two raters. Of 4,080 possible ratings, 4,079 are present.",
        "Both raters favored ChatGPT on fluency. They differed on tone. O rated Claude slightly higher (3.06 versus 3.02), while U rated ChatGPT higher (3.68 versus 3.58). On 61 identical output pairs, the raters recorded 44 and zero overall-score discrepancies, respectively.",
        4,
        138,
        485,
    ),
    (
        "How often the raters agreed",
        "Exact agreement counts identical ratings. Within-one-point agreement also counts adjacent scores. Cohen’s kappa adjusts for agreement expected from the raters’ use of each score. Linear weights give partial credit for nearby scores.",
        "On tone, exact agreement was 47% for Claude and 38% for ChatGPT. Agreement within one point rose to 92% and 93%. Linear-weighted kappa was 0.047 and −0.014, so the raters often scored close together even though their chance-adjusted agreement was weak.",
        5,
        145,
        519,
    ),
    (
        "Do automatic scores track human preferences?",
        "Spearman correlations compare how the metrics and raters rank item-level differences between the models. The lower panel includes only items where Claude and ChatGPT produced different English wording.",
        "On those 143 pairs, the tone correlations were −0.021 for chrF++, +0.024 for BERTScore F1 and −0.008 for COMET. A higher automatic score gave little indication of which translation received a higher human tone rating.",
        6,
        133,
        509,
    ),
    (
        "Automatic scores across ten situations",
        "Each cell gives the ChatGPT-minus-Claude difference within a situation. Color intensity is scaled separately for each metric. BLEU and chrF++ are calculated over all translations in that situation.",
        "Food and dietary needs favored ChatGPT on all six metrics (17 items). In photography and scenery, BLEU favored ChatGPT by 1.04 points while chrF++ favored Claude by 4.94 points (15 items). These subgroup comparisons are descriptive.",
        7,
        138,
        495,
    ),
    (
        "Human scores across ten situations",
        "Each cell gives the average difference in matched human ratings on the five-point scale. The table includes all ten Class_ID groups.",
        "ChatGPT’s fluency advantage was largest for health and safety (+0.73 across 13 items) and small for interface filters (+0.03 across 30). Tone differences changed direction across situations. The spontaneous-reaction estimates are based on only four items.",
        8,
        138,
        495,
    ),
]
for title, intro, ex, k, y0, y1 in sections:
    doc.add_page_break()
    doc.add_heading(title, 1)
    p(intro)
    im = Image.open(next(FIGURES.glob(f"{k:02d}_*.png")))
    width, height = im.size
    crop = im.crop(
        (
            round(32 / 900 * width),
            round(y0 / 600 * height),
            round(868 / 900 * width),
            round(y1 / 600 * height),
        )
    )
    b = BytesIO()
    crop.save(b, format="PNG")
    b.seek(0)
    pa = doc.add_paragraph()
    pa.paragraph_format.space_after = Pt(9)
    pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pa.add_run().add_picture(b, width=Inches(9.75))
    p(ex)
doc.core_properties.title = "Fluency and tone in Mongolian-to-English translation: Metric summary"
REPORTS.mkdir(exist_ok=True)
doc.save(REPORTS / "Mongolian_Translation_Metric_Summary.docx")
