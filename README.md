# Mongolian–English translation analysis

The project input is **Mongolian_Translation.csv** in this folder. It contains all 33 original columns and 204 source items, each with a Claude and a ChatGPT translation. Extract the entire ZIP before running the code. The scripts locate data and outputs relative to this folder. The notebook uses its sibling Python modules.

## Reproduce the submitted analysis

In a Python 3.11 environment, open a terminal in this folder and run:

```sh
python -m pip install -r requirements.txt
python run_analysis.py
```

This recomputes BLEU, chrF++, human metrics, paired intervals, reference sensitivity and class results. It matches all 408 saved neural-score records to the CSV by item, system, source, reference and translation, checks their system summaries, and rebuilds the diagnostic CSVs, eight PNGs, figure ZIP and PDF chartbook. The saved neural scores let this run complete without downloading models.

## Recompute the neural scores

```sh
python -m pip install -r requirements-neural.txt
python run_analysis.py --refresh-neural
```

The first inference run needs the pretrained model weights. The neural notebook, **Mongolian_BERTScore_COMET.ipynb**, runs the same scoring functions on its own. After using the notebook, run the standard command to refresh the figures. Raw English BERTScore uses RoBERTa-large layer 17, without IDF or baseline rescaling. Reference-based COMET uses Unbabel/wmt22-comet-da. Model outputs in the input CSV are treated as fixed. A CPU or CUDA GPU can be used; floating-point results can vary slightly across devices and libraries.

## Files

| File or folder | Purpose |
|---|---|
| project_paths.py | Resolves the dataset and output folders. |
| translation_metrics.py | Corpus and class scores, human ratings, unweighted kappa, paired bootstrap, and reference sensitivity. The original optional answer-key, binary-similarity and tree-scoring commands are also retained for their separate input formats. |
| semantic_scores.py and Mongolian_BERTScore_COMET.ipynb | Read source, reference and system outputs from the full CSV and calculate BERTScore and COMET. |
| figure_data.py | Joins the saved scorer outputs to the input rows and calculates item-level differences and rank correlations. |
| export_diagnostics.py | Exports wins and ties, distinct-output differences, rater agreement and metric correlations. |
| plot_metrics.py | Renders the eight-page chartbook, individual figures and figure ZIP. |
| results/ | Translation metrics JSON, original BERTScore and COMET item and summary CSVs, and three diagnostic CSVs. |
| figures/ | Eight individual 180 dpi PNG figures, numbered in chartbook order. |
| reports/ | Evaluation and illustrated summary in Word and PDF, metrics chartbook in PDF, and the figure ZIP. |
| build_evaluation_report.py, build_metric_summary.py and report_sources.json | Assemble the Word reports and their citations. The narrative and quoted examples describe this specific 204-item study. |

The default reference is **Proper_Translation**. The reference-sensitivity analysis also scores **English** on its own and both references together. The original **GhatGPT** spelling in rating headers is recognized. Empty ratings stay missing. Model differences are ChatGPT minus Claude. The uncertainty intervals use 5,000 paired item resamples with seed 230.

To rebuild the Word documents after regenerating the figures:

```sh
python build_evaluation_report.py
python build_metric_summary.py
```

To refresh their PDF counterparts, export the rebuilt Word files to PDF from Word or LibreOffice. The figure PDF is rendered directly by Python.
