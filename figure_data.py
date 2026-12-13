"""Join the translations, original ratings and saved item-level scores for plotting."""

import json

import numpy as np
import pandas as pd
from sacrebleu.metrics import CHRF

from project_paths import DATASET, RESULTS
from semantic_scores import METRICS, read_translations, summarize
from translation_metrics import DIMENSIONS, MODELS, read_csv

_, raw = read_csv(DATASET)
models = list(MODELS)
dims = list(DIMENSIONS)
semkeys = METRICS
semlabs = ["BERTScore precision", "BERTScore recall", "BERTScore F1", "COMET"]
n = len(raw)

# Check the source, reference and both outputs before using any saved predictions.
index = ["item", "system"]
expected = read_translations(DATASET).set_index(index)
observed = pd.read_csv(
    RESULTS / "mongolian_semantic_items.csv", keep_default_na=False, float_precision="round_trip"
).set_index(index)
if observed.index.has_duplicates or len(observed) != len(expected):
    raise ValueError("The neural scores must contain one record per item and model.")
observed = observed.reindex(expected.index)
if not observed[["src", "ref", "mt"]].equals(expected):
    raise ValueError(
        "The saved neural scores differ from the input CSV. Run run_analysis.py --refresh-neural."
    )
sem = observed[semkeys].to_numpy(dtype=float).reshape(n, len(models), len(semkeys))
summary = summarize(observed.reset_index()).set_index("metric")
saved = pd.read_csv(RESULTS / "mongolian_semantic_summary.csv").set_index("metric")
if not np.allclose(summary, saved.loc[summary.index, summary.columns], atol=1e-6, rtol=0):
    raise ValueError("The neural summary does not match the item-level scores.")
summ = saved.loc[semkeys].reset_index().to_dict("records")

with (RESULTS / "translation_scores.json").open(encoding="utf8") as stream:
    j = json.load(stream)
au, allj = j["audit"], j["all"]
if allj["n_items"] != n or "by_class_id" not in j:
    raise ValueError("Run run_analysis.py to refresh the lexical and human scores.")

rat = np.full((n, len(models), 2, len(dims)), np.nan)
for i, row in enumerate(raw):
    for m, model in enumerate(models):
        for u, who in enumerate("OU"):
            for d, dimension in enumerate(dims):
                if dimension == "Overall":
                    col = f"{who}_{model}_Score"
                else:
                    col = f"{who}_{model}_{dimension.replace(' ', '_')}"
                    if model == "ChatGPT" and col not in row:
                        col = col.replace("ChatGPT", "GhatGPT")
                if row[col]:
                    rat[i, m, u, d] = float(row[col])
delta = np.nanmean(rat[:, 1] - rat[:, 0], axis=1)
same = np.array([row["Claude_Translation"] == row["ChatGPT_Translation"] for row in raw])
classes = np.array([int(row["Class_ID"]) for row in raw])
clabs = [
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

metric = CHRF(word_order=2)
chrf = np.array(
    [
        [
            metric.sentence_score(row[model + "_Translation"], [row["Proper_Translation"]]).score
            for model in models
        ]
        for row in raw
    ]
)
automatic_delta = np.column_stack([chrf[:, 1] - chrf[:, 0], sem[:, 1] - sem[:, 0]])


def corr(mask):
    """Spearman correlation of paired model differences, with average ranks for ties."""
    automatic = pd.DataFrame(automatic_delta[mask], columns=["chrF++", *semkeys])
    human = pd.DataFrame(delta[mask], columns=dims)
    matrix = pd.concat([automatic, human], axis=1).rank(method="average").corr()
    return matrix.loc[automatic.columns, human.columns].to_numpy()
