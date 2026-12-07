"""Summarize the W50 mechanism criteria and inventory diagnostic products."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def summarize(root):
    info = json.loads((root / "stage-a.json").read_text())
    totals = pd.read_csv(root / "magnitudes.csv")
    terms = pd.read_csv(root / "link-contributions.csv")
    ranges = pd.read_csv(root / "predictor-ranges.csv")
    keys = ["p_occurrence_sum", "expected_count_sum", "extrapolative_share", "novelty_above_q99_share"]
    w46 = totals[totals.scenario.isin(["H0-W46", "H1-W46"])]
    paired = w46[w46.region.isin(["domain", "border corridor", "Mexico", "United States", "Texas"])]
    distance = "distance_to_prev4_positive_log1p"
    available = "prev4_positive_available"
    contrast = []
    for horizon, block in paired.groupby("horizon"):
        change = block.pivot(index="region", columns="scenario", values=keys)
        rows = ranges[(ranges.horizon == horizon) & (ranges.region == "domain")
                      & ranges.scenario.isin(["H0-W46", "H1-W46"]) & ranges.feature.isin([distance, available])]
        rate = rows.pivot(index="feature", columns="scenario", values="range_violation_share")
        reduction = (change["extrapolative_share"]["H0-W46"] - change["extrapolative_share"]["H1-W46"])
        contrast.append({
            "horizon": int(horizon), "extrapolative_share_reduction": reduction.to_dict(),
            "range_violation_share_reduction": (rate["H0-W46"] - rate["H1-W46"]).to_dict(),
            "numerical_gate_pass": bool(reduction["domain"] > .05
                                        and rate.loc[distance, "H1-W46"] < rate.loc[distance, "H0-W46"]
                                        and rate.loc[available, "H1-W46"] < rate.loc[available, "H0-W46"]),
        })
    spatial = []
    for horizon in (1, 2):
        sections = {}
        for proxy in ["H0", "H1"]:
            focal = pd.read_csv(root / f"restricted/{proxy}-W46-maps.csv")
            sections[proxy] = focal[focal.horizon.eq(horizon)].sort_values("model_node_id")
        a, b = sections["H0"], sections["H1"]
        assert a.model_node_id.tolist() == b.model_node_id.tolist()
        metrics = {}
        for key in ["p_occurrence", "expected_count"]:
            x, y = a[key].to_numpy(), b[key].to_numpy()
            metrics[key] = {"h0_positive_range": float(x.max() - x.min()),
                            "h1_positive_range": float(y.max() - y.min()),
                            "rank_correlation": pd.Series(x).corr(pd.Series(y), method="spearman")}
        spatial.append({"horizon": horizon, **metrics})
    print(paired[["scenario", "horizon", "region", *keys]].to_string(index=False))
    print(terms[(terms.region == "border corridor") & (terms.scenario == "H1-W46")][
          ["horizon", "term", "mean_delta"]].to_string(index=False))
    print(json.dumps({"mechanism": contrast, "spatial_variation": spatial}, indent=2))
    figures = sorted((root / "figures").glob("*.png"))
    assert len(figures) == 12
    for figure in figures:
        assert figure.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    products = [path for path in sorted(root.rglob("*")) if path.is_file() and path.name != "artifact-manifest.json"]
    bundle = {"stage": info["classification"], "nominal_issue": "2026-W50",
              "mechanism": contrast, "spatial_variation": spatial,
              "artifacts": [{"path": str(path.relative_to(root)), "bytes": path.stat().st_size,
                             "sha256": digest(path)} for path in products]}
    with (root / "artifact-manifest.json").open("x") as stream:
        json.dump(bundle, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    summarize(parser.parse_args().study)
