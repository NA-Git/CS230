"""Compute BERTScore and reference-based COMET from Mongolian_Translation.csv."""

import argparse
import gc
from pathlib import Path

import numpy as np
import pandas as pd

from project_paths import DATASET, RESULTS
from translation_metrics import MODELS, read_csv, require

METRICS = ["BERTScore_P", "BERTScore_R", "BERTScore_F1", "COMET"]
CHECKPOINT = "Unbabel/wmt22-comet-da"


def read_translations(path=DATASET):
    fields, rows = read_csv(Path(path))
    require(fields, ["Mongolian", "Proper_Translation", *[m + "_Translation" for m in MODELS]])
    records = []
    for item, row in enumerate(rows, 1):
        for name in MODELS:
            record = dict(
                item=item,
                system=name,
                src=row["Mongolian"],
                ref=row["Proper_Translation"],
                mt=row[name + "_Translation"],
            )
            if not all(record.values()):
                raise ValueError(f"Missing scoring text for {name} on item {item}")
            records.append(record)
    return pd.DataFrame.from_records(records)


def score_bert(frame, device):
    from bert_score import BERTScorer

    model = BERTScorer(
        model_type="roberta-large",
        num_layers=17,
        lang="en",
        idf=False,
        rescale_with_baseline=False,
        device=device,
        batch_size=8,
    )
    outputs = model.score(frame.mt.tolist(), frame.ref.tolist(), batch_size=8)
    for column, values in zip(METRICS[:3], outputs):
        frame[column] = values.cpu().numpy()
    print("BERTScore configuration:", model.hash)


def score_comet(frame, device):
    from comet import download_model, load_from_checkpoint

    checkpoint = download_model(CHECKPOINT)
    model = load_from_checkpoint(checkpoint)
    data = frame[["src", "mt", "ref"]].to_dict("records")
    result = model.predict(
        data,
        batch_size=8,
        gpus=int(device == "cuda"),
        accelerator="gpu" if device == "cuda" else "cpu",
        num_workers=0,
    )
    frame["COMET"] = result.scores
    print("COMET checkpoint:", checkpoint)


def summarize(frame):
    paired = frame.pivot(index="item", columns="system", values=METRICS)
    if not np.isfinite(paired.to_numpy()).all():
        raise ValueError("Every source item must have four finite scores for both systems.")
    rng = np.random.default_rng(230)
    draws = rng.integers(0, len(paired), size=(5000, len(paired)))
    rows = []
    for metric in METRICS:
        claude = paired[metric, "Claude"].to_numpy()
        chatgpt = paired[metric, "ChatGPT"].to_numpy()
        delta = chatgpt - claude
        lo, hi = np.percentile(delta[draws].mean(axis=1), [2.5, 97.5])
        rows.append(
            dict(
                metric=metric,
                items=len(delta),
                Claude=claude.mean(),
                ChatGPT=chatgpt.mean(),
                ChatGPT_minus_Claude=delta.mean(),
                lower_95=lo,
                upper_95=hi,
            )
        )
    return pd.DataFrame(rows)


def run(path=DATASET, output=RESULTS):
    import torch

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    frame = read_translations(path)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    score_bert(frame, device)
    if not np.isfinite(frame[METRICS[:3]].to_numpy()).all():
        raise ValueError("Nonfinite BERTScore output.")
    frame.to_csv(output / "mongolian_bertscore_items.csv", index=False)
    gc.collect()
    if device == "cuda":
        torch.cuda.empty_cache()
    score_comet(frame, device)
    summary = summarize(frame)
    frame.to_csv(output / "mongolian_semantic_items.csv", index=False)
    summary.to_csv(output / "mongolian_semantic_summary.csv", index=False)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DATASET)
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    print(run(args.input, args.output_dir).to_string(index=False))
