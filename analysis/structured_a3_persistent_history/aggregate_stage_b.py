"""Compare H1 with paired H0 conditions by target-week blocks."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from stage_b import LABEL, N, ORIGINS, p5a, p6, read, record, require, verified
from aggregate import bootstrap


COHORTS = {"all": ORIGINS, "development": ORIGINS[:10], "assessment": ORIGINS[12:]}
PAIRED_KEYS = ["origin", "target_week", "horizon", "model_node_id", "observed_count"]


def strata(frame):
    yield "domain", frame
    for name, rows in frame.groupby("country_or_domain_region"):
        yield name, rows
    yield "Texas", frame[frame.texas]
    yield "border corridor", frame[frame.focal]
    yield "frontier", frame[frame.frontier]
    yield "previously unoccupied", frame[~frame.previously_occupied]
    yield "previously occupied", frame[frame.previously_occupied]
    for name, rows in frame.groupby("distance_band"):
        yield f"prior distance {name}", rows


def metrics(frame):
    y = frame.observed_count
    return {**p5a.all_metrics(frame),
            "joint_nll": frame.joint_nll.mean(), "conditional_nll": frame.conditional_nll.mean(),
            "obs_to_expected": y.sum() / frame.expected_count.sum(),
            "interval_coverage": ((frame.low <= y) & (y <= frame.high)).mean(),
            "interval_width": (frame.high - frame.low).mean(),
            "novelty_q50": frame.novelty.median(), "novelty_q95": frame.novelty.quantile(.95),
            **{name.lower() + "_share": frame.support_class.eq(name).mean()
               for name in ("SUPPORTED", "CAUTION", "EXTRAPOLATIVE")}}


def support_and_losses(a, b):
    tests = {
        "brier": (a["brier"] - b["brier"], .002),
        "relative_ap": (1 - a["auprc"] / b["auprc"] if b["auprc"] > 0 else np.nan, .05),
        "calibration_intercept": (abs(a["calibration_intercept"] - b["calibration_intercept"]), .05),
        "expected_mae": (a["full_expected_mae"] - b["full_expected_mae"], .02),
        "conditional_mae": (a["conditional_mae"] - b["conditional_mae"], .10),
        "extrapolative_share": (a["extrapolative_share"] - b["extrapolative_share"], .05),
    }
    return tests


def collect(root):
    declared = read(root / "inputs.json")
    outputs = [root / f"origin-{origin}" for origin in ORIGINS]
    manifests = [read(folder / "complete.json") for folder in outputs]
    for origin, manifest in zip(ORIGINS, manifests):
        require(manifest["classification"] == LABEL and manifest["origin"] == origin and manifest["rows"] == 40*N
                and manifest["inputs_identity"] == record(root / "inputs.json"), f"Invalid origin checkpoint {origin}")
        for artifact in manifest["products"]:
            verified(artifact["path"], artifact["sha256"])
    require(sum(item["rows"] for item in manifests) == declared["expected_rows"], "Scenario panel is incomplete")
    paths = [folder / "predictions.parquet" for folder in outputs]
    long, boot, screen = [], [], []
    for env in (2, 3):
        theoretical = pd.concat([pd.read_parquet(path, filters=[
            ("env_age", "=", env), ("history_age", "=", 1), ("proxy", "=", p6.H0_TARGET_RELATIVE)])
            for path in paths], ignore_index=True)
        for age in range(1, 6):
            f = pd.concat([pd.read_parquet(path, filters=[("env_age", "=", env), ("history_age", "=", age)])
                           for path in paths], ignore_index=True)
            for cohort, origins in COHORTS.items():
                for h in (1, 2):
                    dims = {"cohort": cohort,"environment_age": env,"history_age": age,"horizon": h}
                    per = f[f.origin.isin(origins) & f.horizon.eq(h)]
                    h0 = per[per.proxy.eq(p6.H0_TARGET_RELATIVE)]
                    h1 = per[per.proxy.eq(p6.H1_LAST_AVAILABLE)]
                    ref = theoretical[theoretical.origin.isin(origins) & theoretical.horizon.eq(h)]
                    require(len(h0) == len(h1) == len(ref) == len(origins)*N
                            and np.array_equal(h0[PAIRED_KEYS], h1[PAIRED_KEYS])
                            and np.array_equal(h0[PAIRED_KEYS], ref[PAIRED_KEYS])
                            and not h1.duplicated(PAIRED_KEYS).any(), "Invalid or unpaired origin keys")
                    domain = {}
                    for reference, block in [("matched_H0", h0), ("through_origin_H0", ref), ("H1", h1)]:
                        # Fix every spatial stratum using the matched causal H0 mask.
                        for name, stratum in strata(h0):
                            if len(stratum):
                                values = metrics(block.loc[block.index[h0.index.get_indexer(stratum.index)]])
                                long.append({**dims, "proxy": reference, "region": name, **values})
                                domain[reference, name] = values
                    estimated = {}
                    for reference, block in [("matched_H0", h0), ("through_origin_H0", ref)]:
                        for name, stratum in strata(h0):
                            if not len(stratum):
                                continue
                            indices = h0.index.get_indexer(stratum.index)
                            left = h1.iloc[indices].groupby("target_week").joint_nll.mean()
                            right = block.iloc[indices].groupby("target_week").joint_nll.mean()
                            ci = bootstrap(left, right)
                            ab, bb = domain["H1", name], domain[reference, name]
                            differences = {key + "_delta": ab[key] - bb[key] for key in ab
                                           if key not in ("n", "positives")}
                            relative = {key + "_relative_delta": value / abs(bb[key]) - np.sign(bb[key])
                                        for key, value in ab.items()
                                        if key not in ("n", "positives") and np.isfinite(bb[key]) and bb[key] != 0}
                            boot.append({**dims, "reference": reference, "region": name, **ci, **differences, **relative})
                            estimated[reference, name] = ci
                    ci = estimated["matched_H0", "domain"]
                    earlier, later = domain["matched_H0", "domain"], domain["H1", "domain"]
                    tests = support_and_losses(later, earlier)
                    tests["joint_nll"] = (ci["estimate"], .005)
                    tests["joint_nll_upper"] = (ci["upper"], .005)
                    for region in ("previously unoccupied", "frontier"):
                        if ("H1", region) in domain:
                            tests[f"{region}_brier"] = (
                                domain["H1", region]["brier"] - domain["matched_H0", region]["brier"], .002)
                    for region in ("Mexico", "U.S.-to-40N"):
                        if ("H1", region) in domain:
                            tests[f"{region}_extrapolative_share"] = (
                                domain["H1", region]["extrapolative_share"]
                                - domain["matched_H0", region]["extrapolative_share"], .05)
                    if age + h >= 5:
                        tests["collapsed_support_improvement"] = (tests["extrapolative_share"][0], -0.05)
                    failures = [name for name, (value, upper) in tests.items() if not np.isfinite(value) or value > upper]
                    screen.append({**dims, "pass": not failures, "failures": " | ".join(failures),
                                   **{name: metric[0] for name, metric in tests.items()}})
    for name, rows in [("metrics", long), ("paired", boot), ("screen", screen)]:
        pd.DataFrame(rows).to_csv(root / f"{name}.csv", index=False)
    for name in ("spatial", "range-violations"):
        pd.concat([pd.read_csv(folder / f"{name}.csv") for folder in outputs]).to_csv(root / f"{name}.csv", index=False)
    p5a.write_json(root / "evaluation-manifest.json", {
        "classification": LABEL, "inputs": record(root / "inputs.json"), "rows": declared["expected_rows"],
        "wall_seconds_sum": sum(item["runtime_seconds"] for item in manifests),
        "summaries": [record(root / f"{name}.csv") for name in ("metrics", "paired", "screen", "spatial",
                                                             "range-violations")],
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    collect(parser.parse_args().output)
