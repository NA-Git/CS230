#!/usr/bin/env python3
"""Score Mongolian–English translations and separately annotated benchmark tasks.

Translation (Python 3.8+, install sacrebleu==2.5.1 numpy):
  python translation_metrics.py translate Mongolian_Translation.csv
  python translation_metrics.py translate Mongolian_Translation.csv --by-class --output scores.json
  python translation_metrics.py translate Mongolian_Translation.csv --reference English --reference "Proper Translation"

Default reference is "Proper Translation". Repeating --reference evaluates the
specified columns together as alternative references. For reference sensitivity,
run each reference alone as well. Both systems use exactly the same source rows.
Blank hypotheses are scored as empty translations. Blank references are errors.
Human scores are independent of the reference choice. Overall and Tone Match
are pilot-specific dimensions. An overall score's rubric must be verified
before interpreting it as a translation-quality measure.

Auxiliary inputs (all use existing predictions; no model inference):
  python translation_metrics.py answers answers.csv
    Required columns: model,task,item_id,gold,prediction. One row per expected
    response, even for a nonresponse. Supply extracted final answers, e.g. B
    or 42; group by MM-Eval dimension, MonMLU subject or TM-Bench task.
    Equality is case-sensitive after trimming outer whitespace.
  python translation_metrics.py similarity similarity.csv --positive 1 --negative 0
    Same columns, binary pair-equivalence predictions (TM-MRPC). Blank or
    invalid predictions are rejected; resolve them under a declared policy.
  python translation_metrics.py trees annotations.jsonl
    One JSON object per sentence per model. Example (zero-based, end exclusive):
    {"model":"parser","item_id":"1","tokens":["a","b"],"gold_pos":["N","V"],
     "pred_pos":["N","V"],"gold_spans":[[0,2,"S"]],"pred_spans":[[0,2,"S"]]}
    Put each object on ONE line. Use the same tokenization and label inventory
    for both annotations. Supply constituent spans only. Root, punctuation and
    unary inclusion follow the supplied annotations; record that convention.
    --unlabeled compares boundaries only. These are MonTree-style diagnostics.

Prints JSON, or writes it with --output FILE after the subcommand.
TM-Bench sections 5.3 and 6.3, Tables 5–6; MM-Eval section 4, Table 1;
MonTree sections 4.2–4.3; Evaluating Large Language Models in Mongolian
section 5.1. English 13a tokenization and incomplete-rating policies below
are explicit choices for this pilot. The published test sets differ.
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from project_paths import DATASET

MODELS = ("Claude", "ChatGPT")
RATERS = ("Oyu", "Uelun")
DIMENSIONS = ("Fluency", "Adequacy", "Faithfulness", "Tone Match", "Overall")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if not fields or len(fields) != len(set(fields)):
            raise ValueError("CSV needs a header with unique names")
        data = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong number of columns near line {reader.line_num}")
            cleaned = {k: v.strip() for k, v in row.items()}
            if any(cleaned.values()):
                data.append(cleaned)
    if not data:
        raise ValueError("No nonblank data rows")
    return fields, data


def require(fields, required):
    missing = sorted(set(required) - set(fields))
    if missing:
        raise ValueError(f"Missing columns: {missing}")


def rating_columns(fields):
    columns = {}
    for model in MODELS:
        for rater in RATERS:
            for dimension in DIMENSIONS:
                if dimension == "Overall":
                    names = [f"{rater} {model} Score"]
                else:
                    names = [f"{rater[0]} {model} {dimension}"]
                    if model == "ChatGPT":
                        names.append(f"{rater[0]} GhatGPT {dimension}")
                matches = [name for name in names if name in fields]
                if len(matches) != 1:
                    raise ValueError(f"Expected exactly one rating column among {names}")
                columns[model, rater, dimension] = matches[0]
    return columns


def rating(value, column):
    if not value:
        return None
    number = float(value)
    if number not in (1, 2, 3, 4, 5):
        raise ValueError(f"{column}: expected an integer from 1 to 5, got {value!r}")
    return int(number)


def kappa(pairs):
    """Unweighted Cohen's kappa on co-rated items; null if undefined."""
    if not pairs:
        return None
    a, b = zip(*pairs)
    counts_a, counts_b = Counter(a), Counter(b)
    n = len(pairs)
    observed = sum(x == y for x, y in pairs)
    expected_numerator = sum(counts_a[x] * counts_b[x] for x in counts_a)
    denominator = n * n - expected_numerator
    return (n * observed - expected_numerator) / denominator if denominator else None


def human_summary(rows, columns):
    summary, paired = {}, {}
    for dimension in DIMENSIONS:
        summary[dimension] = {}
        for model in MODELS:
            by_rater = {r: [] for r in RATERS}
            item_means, both = [], []
            for row in rows:
                values = []
                for rater in RATERS:
                    col = columns[model, rater, dimension]
                    score = rating(row[col], col)
                    if score is not None:
                        values.append(score)
                        by_rater[rater].append(score)
                if values:
                    item_means.append(mean(values))
                if len(values) == 2:
                    both.append(values)
            summary[dimension][model] = {
                "mean_across_rated_items": mean(item_means) if item_means else None,
                "n_rated_items": len(item_means),
                "by_rater": {
                    r: {"n": len(v), "mean": mean(v) if v else None} for r, v in by_rater.items()
                },
                "n_corated": len(both),
                "cohen_kappa_unweighted": kappa(both),
            }
        # Every comparison below uses the same rater(s) for both models on
        # the same item. This matters particularly for the overall score.
        deltas = []
        for row in rows:
            differences = []
            for rater in RATERS:
                a, b = (columns[m, rater, dimension] for m in MODELS)
                if row[a] and row[b]:
                    differences.append(rating(row[b], b) - rating(row[a], a))
            if differences:
                deltas.append(mean(differences))
        paired[dimension] = {
            "n_matched_items": len(deltas),
            "mean_chatgpt_minus_claude": mean(deltas) if deltas else None,
        }
    return {"dimension_scores": summary, "paired_human_differences": paired}


def translation_audit(rows, columns, references):
    """Keep the source pair together in every corpus bootstrap draw."""
    import numpy as np
    from sacrebleu.metrics import BLEU, CHRF

    streams = [[r[k] for r in rows] for k in references]
    outputs = [[r[f"{m} Translation"] for r in rows] for m in MODELS]
    same = [r for r in rows if r["Claude Translation"] == r["ChatGPT Translation"]]
    audit = {
        "identical_outputs": len(same),
        "different_overall_on_identical": {},
        "distinct_mongolian": len({r["Mongolian"] for r in rows}),
        "bootstrap_replicates": 5000,
        "seed": 230,
        "paired_95pct_CI": {},
    }
    rng = np.random.default_rng(audit["seed"])
    n = len(rows)
    draws = rng.integers(n, size=(audit["bootstrap_replicates"], n))

    def interval(differences):
        return np.percentile(differences, [2.5, 97.5]).tolist()

    for name, metric in [("BLEU", BLEU(tokenize="13a")), ("chrF++", CHRF(word_order=2))]:
        # The sufficient statistics API belongs to the pinned SacreBLEU 2.5.1 release.
        replicate_scores = []
        for hyp in outputs:
            stats = np.asarray(metric._extract_corpus_statistics(hyp, streams))
            scores = []
            for offset in range(0, len(draws), 100):
                totals = stats[draws[offset : offset + 100]].sum(axis=1)
                scores.extend(metric._compute_score_from_stats(t.tolist()).score for t in totals)
            replicate_scores.append(np.array(scores))
        audit["paired_95pct_CI"][name] = interval(replicate_scores[1] - replicate_scores[0])
    for dimension in DIMENSIONS:
        deltas = []
        for row in rows:
            matched = []
            for rater in RATERS:
                a, b = [row[columns[m, rater, dimension]] for m in MODELS]
                if a and b:
                    matched.append(float(b) - float(a))
            deltas.append(mean(matched) if matched else np.nan)
        audit["paired_95pct_CI"][dimension] = (
            interval(np.nanmean(np.array(deltas)[draws], axis=1))
            if np.isfinite(deltas).any()
            else None
        )
    for rater in RATERS:
        a, b = [columns[m, rater, "Overall"] for m in MODELS]
        audit["different_overall_on_identical"][rater] = sum(
            bool(r[a] and r[b]) and r[a] != r[b] for r in same
        )
    audit["reference_sensitivity"] = {}
    for refs in [["English"], ["Proper Translation"], ["English", "Proper Translation"]]:
        if any(not r.get(k) for r in rows for k in refs):
            continue
        ref_streams = [[r[k] for r in rows] for k in refs]
        audit["reference_sensitivity"][" + ".join(refs)] = {
            m: {
                "BLEU": BLEU(tokenize="13a").corpus_score(h, ref_streams).score,
                "chrF++": CHRF(word_order=2).corpus_score(h, ref_streams).score,
            }
            for m, h in zip(MODELS, outputs)
        }
    return audit


def translation(args):
    from sacrebleu.metrics import BLEU, CHRF

    fields, rows = read_csv(args.input)

    # Normalize only the translation schema. Class_ID remains the grouping key.
    def canonical(name):
        if name == "Class_ID":
            return name
        label = name.replace("_", " ")
        for initial, rater in (("O", "Oyu"), ("U", "Uelun")):
            for model in MODELS:
                if label == f"{initial} {model} Score":
                    return f"{rater} {model} Score"
        return label

    fields = [canonical(k) for k in fields]
    if len(set(fields)) != len(fields):
        raise ValueError("Ambiguous headers after normalization")
    rows = [{canonical(k): v for k, v in row.items()} for row in rows]
    references = (
        [canonical(k) for k in args.reference] if args.reference else ["Proper Translation"]
    )
    if len(set(references)) != len(references):
        raise ValueError("Each reference column must be distinct")
    require(fields, ["Mongolian", *references, *(f"{m} Translation" for m in MODELS)])
    columns = rating_columns(fields)
    for i, row in enumerate(rows, 1):
        if not all(row[k] for k in ["Mongolian", *references]):
            raise ValueError(f"Nonblank data row {i} has a missing source or reference")

    def score(sample):
        streams = [[r[k] for r in sample] for k in references]
        scores = {}
        for model in MODELS:
            hyp = [r[f"{model} Translation"] for r in sample]
            bleu = BLEU(tokenize="13a", lowercase=False, smooth_method="exp")
            chrf = CHRF(char_order=6, word_order=2, beta=2)
            scores[model] = {
                "n_empty_outputs": hyp.count(""),
                "BLEU": bleu.corpus_score(hyp, streams).score,
                "chrF++": chrf.corpus_score(hyp, streams).score,
                "BLEU_signature": str(bleu.get_signature()),
                "chrF++_signature": str(chrf.get_signature()),
            }
        return {"n_items": len(sample), "automatic": scores, **human_summary(sample, columns)}

    result = {"reference_columns": references, "all": score(rows)}
    result["audit"] = translation_audit(rows, columns, references)
    if args.by_class:
        require(fields, ["Class_ID"])
        groups = defaultdict(list)
        for row in rows:
            groups[row["Class_ID"] or "(missing)"].append(row)
        result["by_class_id"] = {k: score(v) for k, v in groups.items()}
    return result


def prf(correct, predicted, gold):
    """Percent scale; zero when the corresponding denominator is zero."""
    return {
        "precision_pct": 100 * correct / predicted if predicted else 0.0,
        "recall_pct": 100 * correct / gold if gold else 0.0,
        "f1_pct": 200 * correct / (predicted + gold) if predicted + gold else 0.0,
    }


def answer_scores(args):
    fields, rows = read_csv(args.input)
    require(fields, ["model", "task", "item_id", "gold", "prediction"])
    groups, keys = defaultdict(list), set()
    for row in rows:
        key = tuple(row[k] for k in ("model", "task", "item_id"))
        if not all(key) or not row["gold"] or key in keys:
            raise ValueError(f"Blank ID, blank answer key or duplicate response: {key}")
        keys.add(key)
        groups[key[:2]].append((row["gold"], row["prediction"]))
    out = []
    for (model, task), pairs in groups.items():
        entry = {"model": model, "task": task, "n": len(pairs)}
        if args.command == "answers":
            hits = sum(g == p for g, p in pairs)
            entry.update(
                correct=hits,
                blank=sum(not p for g, p in pairs),
                accuracy_pct=100 * hits / len(pairs),
            )
        else:
            pos, neg = args.positive, args.negative
            if (
                not neg
                or not pos
                or neg == pos
                or any(x not in (neg, pos) for pair in pairs for x in pair)
            ):
                raise ValueError("Binary scoring requires two distinct, valid labels on every row")
            tp = sum(g == p == pos for g, p in pairs)
            pred_n = sum(p == pos for g, p in pairs)
            gold_n = sum(g == pos for g, p in pairs)
            entry.update(
                tp=tp,
                fp=pred_n - tp,
                fn=gold_n - tp,
                tn=len(pairs) - pred_n - gold_n + tp,
                **prf(tp, pred_n, gold_n),
            )
        out.append(entry)
    return out


def spans(values, length, unlabeled):
    if not isinstance(values, list):
        raise ValueError("Expected an array of [start, end, label] spans")
    found = set()
    for start, end, label in values:
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= length
            or not isinstance(label, str)
            or not label.strip()
        ):
            raise ValueError(f"Invalid constituent: {[start, end, label]}")
        found.add((start, end) if unlabeled else (start, end, label))
    return found


def tree_scores(args):
    totals, seen = defaultdict(Counter), set()
    with args.input.open(encoding="utf-8-sig") as stream:
        for i, line in enumerate(stream, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            require(
                row,
                ["model", "item_id", "tokens", "gold_pos", "pred_pos", "gold_spans", "pred_spans"],
            )
            key = row["model"], row["item_id"]
            if not all(isinstance(x, str) and x.strip() for x in key) or key in seen:
                raise ValueError(f"Duplicate or invalid model/item_id on line {i}")
            seen.add(key)
            tokens, gold, pred = (row[k] for k in ("tokens", "gold_pos", "pred_pos"))
            if not all(
                isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v)
                for v in (tokens, gold, pred)
            ) or not len(tokens) == len(gold) == len(pred):
                raise ValueError(f"Expected one POS tag per shared token on line {i}")
            gs, ps = (
                spans(row[k], len(tokens), args.unlabeled) for k in ("gold_spans", "pred_spans")
            )
            t = totals[key[0]]
            t.update(
                sentences=1,
                tokens=len(tokens),
                pos_correct=sum(a == b for a, b in zip(gold, pred)),
                gold_spans=len(gs),
                pred_spans=len(ps),
                matching_spans=len(gs & ps),
            )
    if not totals:
        raise ValueError("No annotated sentences")
    return {
        m: {
            **t,
            "pos_accuracy_pct": 100 * t["pos_correct"] / t["tokens"],
            "bracketing": "unlabeled" if args.unlabeled else "labeled",
            **prf(t["matching_spans"], t["pred_spans"], t["gold_spans"]),
        }
        for m, t in totals.items()
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name, func in [
        ("translate", translation),
        ("answers", answer_scores),
        ("similarity", answer_scores),
        ("trees", tree_scores),
    ]:
        sub = commands.add_parser(name)
        if name == "translate":
            sub.add_argument("input", nargs="?", type=Path, default=DATASET)
        else:
            sub.add_argument("input", type=Path)
        sub.add_argument("--output", type=Path, help="Write JSON instead of printing to stdout")
        sub.set_defaults(run=func)
        if name == "translate":
            sub.add_argument(
                "--reference", action="append", help="Repeat to use multiple reference columns"
            )
            sub.add_argument("--by-class", action="store_true", help="Also score each Class_ID")
        if name == "similarity":
            sub.add_argument("--positive", required=True)
            sub.add_argument("--negative", required=True)
        if name == "trees":
            sub.add_argument("--unlabeled", action="store_true")
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.input.resolve():
        parser.error("Choose an output path different from the input file")
    try:
        result = args.run(args)
        content = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            args.output.write_text(content + "\n", encoding="utf-8")
        else:
            print(content)
    except ModuleNotFoundError as exc:
        if exc.name != "sacrebleu":
            raise
        parser.exit(
            2, "Install the translation dependency: python -m pip install sacrebleu==2.5.1 numpy\n"
        )
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
