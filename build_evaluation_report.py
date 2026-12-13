from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.enum.text import WD_ALIGN_PARAGRAPH
import json
from project_paths import ROOT, RESULTS, REPORTS
from docx.opc.packuri import PackURI
from docx.opc.part import XmlPart

j = json.load((RESULTS / "translation_scores.json").open(encoding="utf8"))
a = j["all"]
audit = j["audit"]
models = ["Claude", "ChatGPT"]
urls = json.load((ROOT / "report_sources.json").open(encoding="utf8"))
doc = Document()
sec = doc.sections[0]
sec.page_width = Inches(8.5)
sec.page_height = Inches(11)
for k in ["top_margin", "bottom_margin", "left_margin", "right_margin"]:
    setattr(sec, k, Inches(1))
for st in ("Normal", "Title", "Heading 1", "Heading 2"):
    s = doc.styles[st]
    s.font.name = "Times New Roman"
    s.font.size = Pt({"Normal": 12, "Title": 19, "Heading 1": 15, "Heading 2": 13}[st])
    s.font.color.rgb = RGBColor(0, 0, 0)
    fonts = s.element.get_or_add_rPr().rFonts
    for key in list(fonts.attrib):
        if "Theme" in key or "theme" in key:
            del fonts.attrib[key]
    for side in ["ascii", "hAnsi", "eastAsia", "cs"]:
        fonts.set(qn("w:" + side), "Times New Roman")
    for b in s.element.xpath("./w:pPr/w:pBdr"):
        b.getparent().remove(b)
    pf = s.paragraph_format
    pf.space_after = Pt(6)
    pf.space_before = Pt(0 if st in ("Title", "Normal") else 10)
    pf.line_spacing = 1.1


def p(s):
    return doc.add_paragraph(s)


def h(s):
    return doc.add_heading(s, 2)


def page(s):
    doc.add_page_break()
    doc.add_heading(s, 1)


def tbl(headers, rows, widths, nums):
    t = doc.add_table(rows=0, cols=len(widths))
    t.autofit = False
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    for i, row in enumerate([headers] + rows):
        cells = t.add_row().cells
        for k, (cell, v) in enumerate(zip(cells, row)):
            cell.width = Inches(widths[k])
            pa = cell.paragraphs[0]
            pf = pa.paragraph_format
            pf.space_before = Pt(3)
            pf.space_after = Pt(3)
            pf.line_spacing = 1.02
            if k in nums:
                pa.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = pa.add_run(str(v))
            run.bold = i == 0
            run.font.size = Pt(10.5)
            sh = OxmlElement("w:shd")
            sh.set(qn("w:fill"), "DCE3E7" if i == 0 else ("F1F4F5" if i % 2 == 0 else "FFFFFF"))
            cell._tc.get_or_add_tcPr().append(sh)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def link(pa, name, file):
    hyper = OxmlElement("w:hyperlink")
    hyper.set(qn("r:id"), pa.part.relate_to(urls[file], RT.HYPERLINK, is_external=True))
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "254A65")
    rpr.append(col)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(u)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = name
    r.append(t)
    hyper.append(r)
    pa._p.append(hyper)


footnotes = OxmlElement("w:footnotes")
footnote_part = XmlPart(
    PackURI("/word/footnotes.xml"),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
    footnotes,
    doc.part.package,
)
doc.part.relate_to(footnote_part, RT.FOOTNOTES)
for fid, tag in [(-1, "separator"), (0, "continuationSeparator")]:
    entry = OxmlElement("w:footnote")
    entry.set(qn("w:type"), tag)
    entry.set(qn("w:id"), str(fid))
    paragraph = OxmlElement("w:p")
    run = OxmlElement("w:r")
    run.append(OxmlElement("w:" + tag))
    paragraph.append(run)
    entry.append(paragraph)
    footnotes.append(entry)


def note(pa, text, file, anchor):
    fid = str(len(footnotes) - 1)
    run = pa.add_run()
    run.font.superscript = True
    ref = OxmlElement("w:footnoteReference")
    ref.set(qn("w:id"), fid)
    run._r.append(ref)
    entry = OxmlElement("w:footnote")
    entry.set(qn("w:id"), fid)
    footnotes.append(entry)
    paragraph = OxmlElement("w:p")
    entry.append(paragraph)
    mark = OxmlElement("w:r")
    mark.append(OxmlElement("w:footnoteRef"))
    paragraph.append(mark)
    before, _, after = text.partition(anchor)
    for value, linked in [(" " + before, False), (anchor, True), (after, False)]:
        target = paragraph
        if linked:
            target = OxmlElement("w:hyperlink")
            target.set(
                qn("r:id"), footnote_part.relate_to(urls[file], RT.HYPERLINK, is_external=True)
            )
            paragraph.append(target)
        r = OxmlElement("w:r")
        target.append(r)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = value
        r.append(t)


f = sec.footer.paragraphs[0]
f.alignment = WD_ALIGN_PARAGRAPH.CENTER
fld = OxmlElement("w:fldSimple")
fld.set(qn("w:instr"), "PAGE")
f._p.append(fld)
doc.add_heading("Mongolian–English translation evaluation", 0)
q = p(
    "Across 204 tourism translations, both raters gave ChatGPT higher average fluency scores. Its advantage was 0.30 points on a five-point scale. The two systems were much closer on adequacy, faithfulness and tone. The overall score favored Claude, but different marks for identical translations make that score difficult to interpret."
)
note(
    q,
    "Mongolian_Translation.csv, 204 paired records, model outputs and O/U rating columns. All tables and item examples use this file. Item numbers count from the first data row.",
    "Mongolian_Translation.csv",
    "Mongolian_Translation.csv",
)
h("Reference-based translation scores")
q = p(
    "Each model translated the same Mongolian sources. The primary reference is Proper_Translation. BLEU measures word-sequence overlap. chrF++ combines character and word overlap and gives greater weight to recall. Both run from 0 to 100. TM-Bench uses these metrics for traditional Mongolian and Chinese. Here the target is English."
)
note(
    q,
    "Zhenjie Gao, Feilong Bao, and Aruukhan Bai, “TM-Bench,” pp. 5–6, evaluation metrics and machine translation.",
    "TM-Bench(4).pdf",
    "TM-Bench",
)


def fmt(x):
    return f"{x:.2f}"


def diff(x):
    return f"{x:+.2f}".replace("-", "−")


def ci(k):
    return " to ".join(diff(x) for x in audit["paired_95pct_CI"][k])


tbl(
    ["Metric", "Claude", "ChatGPT", "Difference¹", "95% interval"],
    [
        [
            m,
            *[fmt(a["automatic"][g][m]) for g in models],
            diff(a["automatic"]["ChatGPT"][m] - a["automatic"]["Claude"][m]),
            ci(m),
        ]
        for m in ["BLEU", "chrF++"]
    ],
    [1.26, 0.9, 1.05, 1.1, 2.19],
    {1, 2, 3, 4},
)
p(
    "¹ All differences are ChatGPT minus Claude. Intervals resample the 204 source items together with both translations and their ratings (5,000 draws, seed 230). Both overlap intervals include zero."
)
h("How much does the reference matter?")
s = audit["reference_sensitivity"]
tbl(
    ["English reference(s)", "BLEU, Claude", "BLEU, ChatGPT", "chrF++, Claude", "chrF++, ChatGPT"],
    [
        [label, *[fmt(s[k][g][m]) for m in ("BLEU", "chrF++") for g in models]]
        for k, label in [
            ("English", "English only"),
            ("Proper Translation", "Proper only"),
            ("English + Proper Translation", "Both alternatives"),
        ]
    ],
    [1.40, 1.12, 1.24, 1.30, 1.44],
    {1, 2, 3, 4},
)
p(
    "Changing the reference from Proper_Translation to English reverses the BLEU ordering. Accepting both phrasings leaves a 0.18-point gap. A lexical ranking this sensitive to the editor’s wording gives little basis for choosing a translator."
)
page("What the two raters heard")
p(
    "Each dimension uses the available 1–5 ratings. Each item has equal weight. For model differences, each rater contributes only when they scored both outputs on that dimension. Of 4,080 possible rating cells, 4,079 are filled. U’s ChatGPT faithfulness rating is missing on item 173."
)
dims = list(a["dimension_scores"])
tbl(
    ["Dimension", "Claude", "ChatGPT", "Paired difference", "95% interval"],
    [
        [
            d,
            *[fmt(a["dimension_scores"][d][g]["mean_across_rated_items"]) for g in models],
            diff(a["paired_human_differences"][d]["mean_chatgpt_minus_claude"]),
            ci(d),
        ]
        for d in dims
    ],
    [1.43, 0.75, 0.89, 1.48, 1.95],
    {1, 2, 3, 4},
)
h("Rater agreement and use of the scale")
tbl(
    ["Dimension", "O means¹", "U means¹", "Claude κ", "ChatGPT κ"],
    [
        [
            d,
            *[
                " / ".join(fmt(a["dimension_scores"][d][g]["by_rater"][r]["mean"]) for g in models)
                for r in ("Oyu", "Uelun")
            ],
            *[f"{a['dimension_scores'][d][g]['cohen_kappa_unweighted']:.3f}" for g in models],
        ]
        for d in dims
    ],
    [1.40, 1.38, 1.38, 1.13, 1.21],
    {1, 2, 3, 4},
)
p(
    "¹ Each pair gives Claude / ChatGPT. κ is unweighted Cohen’s kappa for exact agreement beyond chance, computed separately for each model. There are 204 co-rated items per cell except ChatGPT faithfulness (203)."
)
p(
    "Both raters favored ChatGPT on fluency, by 0.27 and 0.33 points. Their tone judgments went in opposite directions. O assigned a tone score of 3 to 190 Claude and 198 ChatGPT outputs. U used more of the scale. This difference in scale use helps explain why exact-score agreement is low."
)
h("Identical wording exposes an overall-score problem")
p(
    "On 61 items both systems produced identical English after trimming whitespace. O gave different overall scores on 44 of them. U gave identical overall scores on all 61. For “One-way ticket” (item 46), O gave Claude 5 and ChatGPT 1, while U gave both 5. Verify the meaning and alignment of O’s overall column before using it to rank systems."
)
page("Where the models differ across situations")
p(
    "The ten classes range from four spontaneous reactions to 32 onboarding items. Each row is scored against Proper_Translation. Read small classes as leads for close reading. Corpus scores on the first page pool all items directly."
)
labels = [
    "Traveler onboarding",
    "UI filters and selections",
    "Flights and transit",
    "Food and dietary needs",
    "Activities and festivals",
    "Photography and scenery",
    "On-site Q&A and local life",
    "Heritage and etiquette",
    "Health and safety",
    "Spontaneous reactions",
]
rows = []
for i, label in enumerate(labels, 1):
    v = j["by_class_id"][str(i)]
    rows.append(
        [
            f"{i}. {label}",
            v["n_items"],
            *[" / ".join(fmt(v["automatic"][g][m]) for g in models) for m in ["BLEU", "chrF++"]],
            diff(v["paired_human_differences"]["Fluency"]["mean_chatgpt_minus_claude"]),
        ]
    )
tbl(
    ["Situation", "Items", "BLEU¹", "chrF++¹", "Fluency Δ"],
    rows,
    [2.15, 0.55, 1.4, 1.40, 1.0],
    {1, 2, 3, 4},
)
p(
    "¹ Score pairs give Claude / ChatGPT. Short interface labels often have fewer than four words, limiting the evidence for BLEU’s longer word sequences. The low filter scores alone cannot establish poor translations."
)
h("Two examples for bilingual review")
p(
    "On item 87, the primary reference says “If Mongolians accidentally step on someone’s foot, they shake hands.” Claude matches it exactly. ChatGPT says “In Mongolia, if you accidentally step on someone’s foot, you shake their hand.” A reviewer can judge whether the move into the second person fits a guide addressing a visitor. BLEU rewards the exact match regardless."
)
p(
    "On item 174, Claude and the reference say “We’d better leave before it gets dark.” ChatGPT says “It’s better to leave before dark.” The timing survives in both versions. The first includes the speaker in the proposed action. A tone rubric can ask whether that shared responsibility matters in a safety warning."
)
page("Reproducing and extending the evaluation")
q = p(
    "The earlier saved scorer used Final_Version_v3_Concise_Tags.csv. In the replacement, all 204 source strings, model-output pairs and class IDs match that scored file after trimming whitespace. Two primary references changed (items 33 and 87). The second rater’s four previously blank dimension columns per model now contain 1,631 of 1,632 possible ratings."
)
note(
    q,
    "Earlier scoring record: pilot_scores.json, reference_columns and all.dimension_scores. File comparison uses the prior scored CSV.",
    "pilot_scores.json",
    "pilot_scores.json",
)
h("Run the scoring code")
p(
    "Place translation_metrics.py and Mongolian_Translation.csv in the same folder. Use Python 3.11 and run the following commands."
)
for cmd in ["python -m pip install -r requirements.txt", "python run_analysis.py"]:
    q = p(cmd)
    q.runs[0].font.size = Pt(10.5)
p(
    "The script handles the GhatGPT header spelling, preserves missing ratings, and emits model, rater and class results. BLEU uses mixed case, 13a tokenization and exponential smoothing. chrF++ uses character order 6, word order 2 and β = 2. Intervals are pointwise and conditional on these raters and on independent items. Shared scenarios could widen them."
)
h("Which paper methods can transfer?")


def para_sources(statement, sources):
    q = p(statement + " ")
    for i, (label, file) in enumerate(sources):
        if i:
            q.add_run(", ")
        link(q, label, file)


para_sources(
    "Answer accuracy needs keyed questions and model answers. Binary precision, recall and F1 need labeled sentence pairs. Linguistic diagnostics need gold token tags or constituent spans and parser predictions. The supplied Python implements those scorers for separately collected inputs.",
    [
        ("MM-Eval", "MM_EVAL(4).pdf"),
        ("MonMLU", "Evaluating Large Language Models in Mongolian(3).pdf"),
        ("TM-Bench", "TM-Bench(4).pdf"),
        ("MonTree", "montree(4).pdf"),
    ],
)
para_sources(
    "Culture and register can guide a blinded review of heritage items. Official cultural or multilingual task scores need their own prompts, keys and, for visual tasks, images. An audio stress study also needs recordings. The CSV measures written pragmatic tone.",
    [
        ("MonCulture-Eval", "Monculture_EVAL(3).pdf"),
        ("MiLiC-Eval", "milic_eval(2).pdf"),
        ("MMA-ASIA", "mm_asia(2).pdf"),
        (
            "word-stress study",
            "Exploration_of_Mongolian_Word_Stress_Research_Methods_Based_on_Intonation_Synthesis_Technology(1).pdf",
        ),
    ],
)
para_sources(
    "For the next tone experiment, randomize untagged, short-tag and micro-tag prompts on held-out scenarios. Log model versions and prompts, blind output order, and have both raters score the same anchors. This file has one output per model per item, so tag effects are unidentified. For quality estimation, collect adjudicated error or release decisions before estimating false acceptance.",
    [
        ("Tone-aware project plan", "Tone-Aware Mongolian Translation_ Deep Learning Plan(1).pdf"),
        ("field guide", "Mongolian_Data_Collection_Field_Guide(1).pdf"),
        ("MTQE whitepaper", "MTQE_Benchmark_Whitepaper(2).pdf"),
    ],
)
doc.core_properties.title = "Mongolian–English translation evaluation"
REPORTS.mkdir(exist_ok=True)
doc.save(REPORTS / "Mongolian_Translation_Evaluation.docx")
