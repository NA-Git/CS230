"""Render the eight original figure panels from the project CSV and verified score exports."""

from pathlib import Path
import zipfile
import numpy as np
import reportlab
import pypdfium2 as pdfium
from project_paths import FIGURES, REPORTS
from figure_data import (
    allj,
    au,
    classes,
    clabs,
    corr,
    delta,
    dims,
    j,
    models,
    n,
    rat,
    same,
    sem,
    semlabs,
    summ,
)

FIGURES.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

W, H = 900, 600
pdf = REPORTS / "Mongolian_Translation_Metrics.pdf"
c = canvas.Canvas(str(pdf), pagesize=(W, H))
c.setTitle("Mongolian–English translation metrics")
c.setAuthor("CS230 Project")
fp = Path(reportlab.__file__).parent / "fonts"
for name, path in [("Sans", "Vera.ttf"), ("Bold", "VeraBd.ttf"), ("Serif", "Vera.ttf")]:
    pdfmetrics.registerFont(TTFont(name, str(fp / path)))
ink = "#182C36"
muted = "#4D656F"
light = "#DDE4E5"
bg = "#FFFFFF"
cl = "#9B4D1C"
gp = "#006E79"
tie = "#DCE3E6"
rule = "#AABAC0"
wash = "#F1F5F5"


def color(z):
    return HexColor(z) if isinstance(z, str) else z


def text(x, y, t, size=11, face="Sans", col=ink, align="left"):
    c.setFillColor(color(col))
    c.setFont(face, size)
    getattr(
        c, {"left": "drawString", "right": "drawRightString", "center": "drawCentredString"}[align]
    )(x, H - y, str(t))


def rect(x, y, w, h, col):
    c.setFillColor(color(col))
    c.rect(x, H - y - h, w, h, stroke=0, fill=1)


def line(x, y, xx, yy, col=light, w=1):
    c.setStrokeColor(color(col))
    c.setLineWidth(w)
    c.line(x, H - y, xx, H - yy)


def dot(x, y, r, col):
    c.setFillColor(color(col))
    c.circle(x, H - y, r, stroke=0, fill=1)


def head(k, section, title, sub):
    text(40, 37, "CS230   /   MONGOLIAN–ENGLISH TRANSLATION", 9, "Bold", gp)
    text(860, 37, section.upper(), 9, "Bold", muted, "right")
    line(40, 48, 860, 48)
    text(40, 89, title, 27, "Serif")
    text(40, 114, sub, 11.5, "Sans", muted)


def foot(num, source):
    line(40, 561, 860, 561)
    text(40, 580, source, 8.7, "Sans", muted)
    text(860, 580, f"{num} / 8", 9, "Bold", muted, "right")
    c.showPage()


def sub(x, y, s):
    text(x, y, s, 12, "Bold")


def f(v, p=2, sgn=False):
    if abs(v) < 0.5 * 10 ** (-p):
        v = 0
    return format(v, ("+" if sgn and v != 0 else "") + f".{p}f").replace("-", "−")


def pos(v, lim, x=410, ww=245):
    return x + ww * (v - lim[0]) / (lim[1] - lim[0])


def axis(y, lim, x=410, ww=245, p=2):
    line(x, y, x + ww, y, rule, 0.8)
    for v in [lim[0], 0, lim[1]]:
        xx = pos(v, lim, x, ww)
        line(xx, y, xx, y + 4, rule)
        text(xx, y + 17, f(v, p), 9, "Sans", muted, "center")


def forest_cols(y):
    for x, t, al in [
        (40, "Metric", "left"),
        (258, "Claude", "right"),
        (352, "ChatGPT", "right"),
        (407, "Paired difference", "left"),
        (858, "Difference  [95% interval]", "right"),
    ]:
        text(x, y, t, 10, "Bold", muted, al)


def forest(y, name, means, d, ci, lim, p):
    text(40, y + 4, name, 12, "Bold")
    text(258, y + 4, f(means[0], p), 12, "Sans", cl, "right")
    text(352, y + 4, f(means[1], p), 12, "Sans", gp, "right")
    line(pos(0, lim), y - 12, pos(0, lim), y + 12, rule, 0.85)
    a, b = [pos(v, lim) for v in ci]
    line(a, y, b, y, ink, 1.8)
    for xx in (a, b):
        line(xx, y - 3, xx, y + 3, ink)
    dot(pos(d, lim), y, 3.8, ink)
    text(
        858,
        y + 4,
        f"{f(d, p, True)}  [{f(ci[0], p, True)}, {f(ci[1], p, True)}]",
        10.5,
        "Sans",
        ink,
        "right",
    )


def note(y, ss):
    for i, s in enumerate(ss):
        text(40, y + 16 * i, s, 10.6, "Sans", muted)


def mix(z, t):
    b = color(z)
    t = min(1, max(0, t))
    return Color(1 - (1 - b.red) * t, 1 - (1 - b.green) * t, 1 - (1 - b.blue) * t)


def cell(x, y, w, h, v, scale, txt):
    intensity = min(abs(v) / scale, 1) * 0.45
    rect(x + 1, y + 1, w - 2, h - 2, mix(gp if v >= 0 else cl, intensity))
    text(x + w / 2, y + h / 2 + 4, txt, 11, "Sans", ink, "center")


def legend(y):
    dot(46, y - 3, 4, cl)
    text(56, y, "Claude higher", 10)
    dot(158, y - 3, 4, gp)
    text(168, y, "ChatGPT higher", 10)


# 1
head(
    1,
    "Automatic evaluation",
    "Automatic translation scores",
    f"{n} paired items. Dots show ChatGPT minus Claude. Horizontal lines show paired 95% bootstrap intervals.",
)
sub(40, 152, "Reference overlap")
forest_cols(176)
for i, k in enumerate(["BLEU", "chrF++"]):
    a = [allj["automatic"][m][k] for m in models]
    forest(204 + i * 31, k, a, a[1] - a[0], au["paired_95pct_CI"][k], (-6, 6), 2)
axis(254, (-6, 6), p=0)
line(40, 295, 860, 295)
sub(40, 322, "BERTScore and COMET")
forest_cols(345)
for i, (s, lab) in enumerate(zip(summ, semlabs)):
    v = [float(s[k]) for k in models]
    forest(
        371 + i * 30,
        lab,
        v,
        float(s["ChatGPT_minus_Claude"]),
        [float(s[k]) for k in ["lower_95", "upper_95"]],
        (-0.01, 0.01),
        5,
    )
axis(480, (-0.01, 0.01), p=2)
note(
    523,
    [
        "BLEU and chrF++ use the primary English reference. BERTScore compares English outputs to that reference.",
        "COMET also uses the Mongolian source. A positive paired difference favors ChatGPT.",
    ],
)
foot(
    1,
    "Sources: translation_scores.json and mongolian_semantic_summary.csv. Bootstrap: 5,000 item resamples, seed 230.",
)
# 2
head(
    2,
    "Human evaluation",
    "Human ratings of translation quality",
    "Mean scores use the 1–5 scale. Model differences pair the same item and rater before averaging.",
)
forest_cols(152)
for i, k in enumerate(dims):
    means = [allj["dimension_scores"][k][m]["mean_across_rated_items"] for m in models]
    forest(180 + 28 * i, k, means, delta[:, i].mean(), au["paired_95pct_CI"][k], (-0.7, 0.7), 2)
axis(310, (-0.7, 0.7), p=1)
sub(40, 365, "Items rated higher for each model")
text(860, 365, f"Counts across {n} source items", 10, "Sans", muted, "right")
for i, k in enumerate(dims):
    y = 384 + 28 * i
    text(40, y + 13, k, 11, "Bold")
    x = 170
    for ct, cc in zip(
        [sum(delta[:, i] < 0), sum(delta[:, i] == 0), sum(delta[:, i] > 0)], [cl, tie, gp]
    ):
        w = ct / n * 685
        rect(x, y, w, 19, cc)
        text(x + w / 2, y + 13, str(ct), 10, "Bold", ink if cc == tie else bg, "center")
        x += w
for x, cc, label in [(170, cl, "Claude higher"), (292, tie, "Tie"), (358, gp, "ChatGPT higher")]:
    rect(x, 529, 11, 9, cc)
    text(x + 17, 537, label, 10)
foot(
    2,
    "Source: Mongolian_Translation.csv. A tie is a zero mean paired difference. Overall-score discrepancies are shown on page 4.",
)
# 3
head(
    3,
    "Reference sensitivity",
    "How reference wording affects BLEU and chrF++",
    f"Both outputs are fixed. Only the accepted English reference changes. Scores are computed over all {n} items.",
)
sens = au["reference_sensitivity"]
ks = ["Proper Translation", "English", "English + Proper Translation"]
for i, (k, lim) in enumerate([("BLEU", (30, 42)), ("chrF++", (54, 63))]):
    y0 = 168 + i * 182
    sub(40, y0, k)
    text(860, y0, "Claude / ChatGPT", 10, "Bold", muted, "right")
    x, w = 255, 435
    for v in np.linspace(lim[0], lim[1], 4):
        xx = x + w * (v - lim[0]) / (lim[1] - lim[0])
        line(xx, y0 + 17, xx, y0 + 120, light)
        text(xx, y0 + 137, f(v, 0), 9, "Sans", muted, "center")
    for h, (key, lab) in enumerate(zip(ks, ["Proper_Translation", "English", "Both references"])):
        y = y0 + 30 + 38 * h
        text(40, y + 4, lab, 12)
        vals = [sens[key][m][k] for m in models]
        xs = [x + (v - lim[0]) / (lim[1] - lim[0]) * w for v in vals]
        line(xs[0], y - 3, xs[1], y + 3, rule, 1.4)
        dot(xs[0], y - 3, 4, cl)
        dot(xs[1], y + 3, 4, gp)
        text(860, y + 4, " / ".join(f(v) for v in vals), 12, "Bold", ink, "right")
dot(45, 522, 4, cl)
text(56, 526, "Claude", 10)
dot(126, 522, 4, gp)
text(137, 526, "ChatGPT", 10)
foot(
    3,
    "Source: translation_scores.json. “Both references” accepts English and Proper_Translation as alternative references for each item.",
)
# 4
head(
    4,
    "Rater behavior",
    "How the raters used the five-point scale",
    "Each strip shows how frequently one rater used each score. Means are printed to the right of the distributions.",
)
pal = ["#E9EEF0", "#C7D7DA", "#96B4BB", "#5A8794", "#255669"]
for m, model in enumerate(models):
    x = 40 + 415 * m
    sub(x, 157, model)
    for j0, t in [(0, "Dimension"), (126, "Rater"), (344, "Mean")]:
        text(x + j0, 183, t, 9.5, "Bold", muted)
    for d, k in enumerate(dims):
        y = 204 + 50 * d
        text(x, y + 14, k, 10.5, "Bold")
        for u in range(2):
            yy = y + 21 * u
            v = rat[:, m, u, d]
            v = v[np.isfinite(v)]
            text(x + 136, yy + 8, "OU"[u], 9.5, "Sans", muted)
            left = x + 159
            for a in range(1, 6):
                w = 173 * np.mean(v == a)
                rect(left, yy - 2, w, 12, pal[a - 1])
                left += w
            text(x + 365, yy + 8, f(v.mean()), 10.5, "Sans", ink, "right")
for i, cc in enumerate(pal):
    rect(41 + 41 * i, 465, 10, 10, cc)
    text(55 + 41 * i, 474, str(i + 1), 10)
text(259, 474, "Rating on the original scale", 10, "Sans", muted)
note(
    505,
    [
        f"Identical English appeared on {same.sum()} items. Overall scores differed on {au['different_overall_on_identical']['Oyu']} pairs for O and {au['different_overall_on_identical']['Uelun']} for U.",
        f"Available rating cells: {np.isfinite(rat).sum():,} of {rat.size:,}.",
    ],
)
foot(
    4,
    "Source: Mongolian_Translation.csv. O and U are the two raters identified in the CSV headers.",
)
# 5
head(
    5,
    "Agreement",
    "Agreement between the two raters",
    "Agreement is computed between O and U, separately for each model. Higher values indicate closer agreement.",
)


def derive(m, d):
    v = rat[:, m, :, d]
    v = v[np.isfinite(v).all(axis=1)]
    a, b = v.T
    gap = abs(a - b)
    ex = np.abs(a[:, None] - b[None, :])
    return [
        np.mean(gap == 0),
        np.mean(gap <= 1),
        1 - np.mean(gap != 0) / np.mean(ex != 0),
        1 - gap.mean() / ex.mean(),
    ]


for gi, (head1, idx, lim) in enumerate(
    [
        ("Exact agreement", 0, (0, 1)),
        ("Within one point", 1, (0, 1)),
        ("Unweighted kappa", 2, (-0.05, 0.25)),
        ("Linear-weighted kappa", 3, (-0.05, 0.25)),
    ]
):
    x = 187 + gi * 169
    w = 119
    text(x + w / 2, 168, head1, 11, "Bold", ink, "center")
    for d, k in enumerate(dims):
        y = 208 + 56 * d
        if gi == 0:
            text(40, y + 6, k, 12, "Bold")
        va = [derive(m, d)[idx] for m in (0, 1)]
        line(x, y, x + w, y, light, 1)
        points = [x + w * (v - lim[0]) / (lim[1] - lim[0]) for v in va]
        for m in (0, 1):
            dot(points[m], y - 3 + m * 6, 3.7, [cl, gp][m])
        labs = [f"{v:.0%}" if idx < 2 else f(v, 3) for v in va]
        text(x + w / 2, y + 22, " / ".join(labs), 10, "Sans", muted, "center")
    text(x, 478, "0%" if idx < 2 else "−0.05", 9, "Sans", muted)
    text(x + w, 478, "100%" if idx < 2 else "0.25", 9, "Sans", muted, "right")
dot(46, 508, 4, cl)
text(56, 512, "Claude", 10)
dot(120, 508, 4, gp)
text(131, 512, "ChatGPT", 10)
note(
    540,
    [
        "Each pair is Claude / ChatGPT. Kappa adjusts for chance agreement. Linear weights give partial credit to nearby scores."
    ],
)
foot(
    5,
    "Source: Mongolian_Translation.csv. Agreement uses items rated by both raters for that model and dimension.",
)
# 6
head(
    6,
    "Metric validity",
    "Do automatic scores track human judgments?",
    "Spearman correlations compare item-level model differences. Positive values mean the two measures tend to favor the same system.",
)
for block, (mask, lab) in enumerate(
    [
        (np.ones(n, dtype=bool), f"All {n} items"),
        (~same, f"{(~same).sum()} items with different English outputs"),
    ]
):
    y0 = 153 + block * 193
    sub(40, y0, lab)
    ma = corr(mask)
    x0 = 268
    w = 116
    for d, k in enumerate(dims):
        text(x0 + w * (d + 0.5), y0 + 24, k, 10, "Bold", muted, "center")
    for i, k in enumerate(["chrF++"] + semlabs):
        y = y0 + 33 + i * 25
        text(40, y + 17, k, 11, "Sans")
        for d in range(5):
            cell(x0 + d * w, y, w, 24, ma[i, d], 0.25, f(ma[i, d], 3, True))
note(
    533,
    [
        f"Distinct-output tone correlations range from {f(ma[:, 3].min(), 3, True)} to {f(ma[:, 3].max(), 3, True)}. Larger absolute values have darker shading."
    ],
)
foot(
    6,
    "Sources: Mongolian_Translation.csv and mongolian_semantic_items.csv. Each difference is ChatGPT minus Claude. Ranks use average ties.",
)
# 7/8
for num in [7, 8]:
    auto = num == 7
    head(
        num,
        "Situation-level comparison",
        "Automatic scores across ten situations" if auto else "Human ratings across ten situations",
        "Cells show ChatGPT minus Claude within each situation. The item counts give the size of each comparison.",
    )
    columns = (
        ["BLEU", "chrF++", "BERTScore P", "BERTScore R", "BERTScore F1", "COMET"] if auto else dims
    )
    vals = []
    for i in range(1, 11):
        mask = classes == i
        if auto:
            m = j["by_class_id"][str(i)]["automatic"]
            v = [m["ChatGPT"][k] - m["Claude"][k] for k in ["BLEU", "chrF++"]] + (
                sem[mask, 1] - sem[mask, 0]
            ).mean(axis=0).tolist()
        else:
            v = delta[mask].mean(axis=0)
        vals.append(v)
    vals = np.array(vals)
    mx = np.maximum(abs(vals).max(axis=0), 0.0001) if auto else np.repeat(abs(vals).max(), 5)
    x0 = 270
    w = 590 / len(columns)
    legend(151)
    text(40, 188, "Situation", 10, "Bold", muted)
    text(252, 188, "Items", 10, "Bold", muted, "right")
    for col, k in enumerate(columns):
        text(x0 + (col + 0.5) * w, 188, k, 10, "Bold", muted, "center")
    for i, s in enumerate(clabs):
        y = 201 + i * 29
        text(40, y + 18, s, 11)
        text(252, y + 18, str(sum(classes == i + 1)), 11, "Sans", muted, "right")
        for col, v in enumerate(vals[i]):
            cell(x0 + col * w, y, w, 28, v, mx[col], f(v, 4 if auto and col >= 2 else 2, True))
    note(
        520,
        [
            "Color intensity is scaled within each metric. BLEU and chrF++ use corpus scores for the situation."
            if auto
            else "Color intensity uses a common scale in rating points. Differences use only matched raters within each item.",
            "Small classes have less stable estimates. Class comparisons are descriptive.",
        ],
    )
    foot(
        num,
        "Sources: translation_scores.json and mongolian_semantic_items.csv."
        if auto
        else "Source: Mongolian_Translation.csv. Situations are the ten original Class_ID groups. See page 4 for the overall-score audit.",
    )
c.save()

# Export the eight pages as 180 dpi PNGs for the report and slide figures.
names = [
    "automatic_metrics",
    "human_ratings",
    "reference_sensitivity",
    "rater_distributions",
    "rater_agreement",
    "correlations",
    "automatic_by_situation",
    "human_by_situation",
]
document = pdfium.PdfDocument(pdf)
try:
    for i, name in enumerate(names):
        page = document[i]
        bitmap = page.render(scale=180 / 72)
        bitmap.to_pil().save(FIGURES / f"{i + 1:02d}_{name}.png")
        bitmap.close()
        page.close()
finally:
    document.close()
with zipfile.ZipFile(
    REPORTS / "Mongolian_Translation_Figures.zip", "w", zipfile.ZIP_DEFLATED
) as archive:
    for i, name in enumerate(names, 1):
        path = FIGURES / f"{i:02d}_{name}.png"
        archive.write(path, path.name)
