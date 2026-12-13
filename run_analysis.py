"""Recompute translation metrics and render all eight figures for the project CSV."""

import argparse
import subprocess
import sys

from project_paths import ROOT, DATASET, RESULTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh-neural",
        action="store_true",
        help="Recompute the saved BERTScore and COMET exports before plotting.",
    )
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)

    def run(script, *arguments):
        subprocess.run([sys.executable, str(ROOT / script), *map(str, arguments)], check=True)

    run(
        "translation_metrics.py",
        "translate",
        DATASET,
        "--by-class",
        "--output",
        RESULTS / "translation_scores.json",
    )
    if args.refresh_neural:
        run("semantic_scores.py", "--input", DATASET, "--output-dir", RESULTS)
    run("export_diagnostics.py")
    run("plot_metrics.py")


if __name__ == "__main__":
    main()
