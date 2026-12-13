"""Export paired outcomes, conditional differences, agreement and rank correlations."""

import numpy as np
import pandas as pd
from figure_data import corr, delta, dims, models, n, rat, same, semkeys
from project_paths import RESULTS

outcomes = []
agreement = []
for d, dimension in enumerate(dims):
    values = delta[:, d]
    outcomes.append(
        dict(
            dimension=dimension,
            Claude_higher=int((values < 0).sum()),
            tie=int((values == 0).sum()),
            ChatGPT_higher=int((values > 0).sum()),
            matched_items=int(np.isfinite(values).sum()),
            different_output_delta=np.nanmean(values[~same]),
            identical_output_nonzero=int(
                np.count_nonzero(np.isfinite(values[same]) & (values[same] != 0))
            ),
        )
    )
    for m, model in enumerate(models):
        pair = rat[:, m, :, d]
        o, u = pair[np.isfinite(pair).all(axis=1)].T
        gap = abs(o - u)
        expected = abs(o[:, None] - u[None, :])
        agreement.append(
            dict(
                dimension=dimension,
                model=model,
                corated=len(o),
                exact_n=int((gap == 0).sum()),
                within_one_n=int((gap <= 1).sum()),
                exact_rate=np.mean(gap == 0),
                within_one_rate=np.mean(gap <= 1),
                kappa_unweighted=1 - np.mean(gap != 0) / np.mean(expected != 0)
                if expected.any()
                else np.nan,
                kappa_linear=1 - gap.mean() / expected.mean() if expected.any() else np.nan,
                kappa_quadratic=1 - np.mean(gap**2) / np.mean(expected**2)
                if expected.any()
                else np.nan,
                O_low_1_or_2=int((o <= 2).sum()),
                U_low_1_or_2=int((u <= 2).sum()),
            )
        )
pd.DataFrame(outcomes).to_csv(RESULTS / "paired_outcomes.csv", index=False)
pd.DataFrame(agreement).to_csv(RESULTS / "rater_agreement.csv", index=False)
frames = []
for label, mask in [("all", np.ones(n, dtype=bool)), ("different_outputs", ~same)]:
    frame = pd.DataFrame(corr(mask), index=["chrF++", *semkeys], columns=dims)
    frame.index.name = "metric"
    frames.append(frame.assign(subset=label, items=int(mask.sum())).reset_index())
pd.concat(frames, ignore_index=True).to_csv(RESULTS / "metric_correlations.csv", index=False)
