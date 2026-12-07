"""Evaluate the locked screens and write disclosure-safe aggregate evidence."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from archived import CANDIDATES, COHORTS, N, ROSTER
from aggregate_stage_b import metrics as base_metrics, strata
from stage_b import p5a, read, record, require, verified
from strategies import SCHEDULES

KEYS = ["origin", "target_week", "horizon", "model_node_id", "observed_count"]
REGIONS = {"Mexico", "U.S.-to-40N", "Texas", "border corridor", "frontier", "previously unoccupied"}


def metrics(frame):
    values = base_metrics(frame)
    y = frame.observed_count
    d = (frame.expected_count - y).abs()
    ratio = values["obs_to_expected"]
    values.update({"calibration_intercept_error": abs(values["calibration_intercept"]),
                   "calibration_slope_error": abs(values["calibration_slope"] - 1),
                   "relative_count_error": 1/ratio - 1 if ratio > 0 else np.nan,
                   "absolute_log_oe": abs(np.log(ratio)) if ratio > 0 else np.nan,
                   "expected_mae_zero_cells": d[y.eq(0)].mean(),
                   "expected_mae_positive_cells": d[y.gt(0)].mean(),
                   "positive_weeks": frame.loc[y.gt(0), "target_week"].nunique(),
                   "target_week_blocks": frame.target_week.nunique()})
    if frame.strategy.iloc[0] in SCHEDULES:
        for name in ("supported_share","caution_share","extrapolative_share","novelty_q50","novelty_q95"):
            values[name] = np.nan
    return values


def comparison(a,b):
    x = a.groupby("target_week").joint_nll.mean()
    y = b.groupby("target_week").joint_nll.mean()
    require(x.index.equals(y.index), "Target-week blocks differ")
    array = (x-y).to_numpy()
    if not len(array):
        return dict.fromkeys(["difference","lower","upper","two_week_lower","two_week_upper"],np.nan)
    rng = np.random.default_rng(20261029)
    draws = rng.integers(0,len(array),size=(199,len(array)))
    bounds = np.quantile(array[draws].mean(axis=1),[.025,.975])
    starts = rng.integers(0,len(array),size=(199,(len(array)+1)//2))
    two = ((starts[...,None]+np.arange(2))%len(array)).reshape(199,-1)[:,:len(array)]
    longer = np.quantile(array[two].mean(axis=1),[.025,.975])
    return {"difference":float(array.mean()),"lower":float(bounds[0]),"upper":float(bounds[1]),
            "two_week_lower":float(longer[0]),"two_week_upper":float(longer[1])}


def assess(a,b,ci,collapsed,strategy):
    tests = {
        "joint_nll": (ci["difference"],.005), "joint_nll_upper": (ci["upper"],.005),
        "brier":(a["brier"]-b["brier"],.002),
        "relative_ap_loss":(1-a["auprc"]/b["auprc"] if b["auprc"]>0 else np.nan,.05),
        "expected_mae":(a["full_expected_mae"]-b["full_expected_mae"],.02),
        "conditional_mae":(a["conditional_mae"]-b["conditional_mae"],.10),
        "intercept_deterioration":(a["calibration_intercept_error"]-b["calibration_intercept_error"],.05),
        "slope_deterioration":(a["calibration_slope_error"]-b["calibration_slope_error"],.10),
        "absolute_intercept":(a["calibration_intercept_error"],.2),
        "absolute_slope_error":(a["calibration_slope_error"],.2),
        "absolute_log_oe":(a["absolute_log_oe"],np.log(1.25)),
        "log_oe_deterioration":(a["absolute_log_oe"]-b["absolute_log_oe"],np.log(1.10))}
    if strategy not in SCHEDULES:
        delta = a["extrapolative_share"]-b["extrapolative_share"]
        tests["extrapolative_share"] = (delta,.05)
        if strategy=="H2" and collapsed:
            tests["collapsed_support_improvement"] = (delta,-.05)
    failing = [name for name,(value,cutoff) in tests.items() if not np.isfinite(value) or value > cutoff+1e-12]
    if strategy not in SCHEDULES and a["extrapolative_share"] == 1:
        failing.append("universally_extrapolative")
    return failing, {name:value for name,(value,_) in tests.items()}


def subset(paths,estimand,env,age):
    return pd.concat([pd.read_parquet(path,filters=[("estimand","=",estimand),("env_age","=",env),
                                                   ("history_age","=",age)]) for path in paths],
                     ignore_index=True)


def summarize(root, paths, origins, cohort, estimand):
    all_metrics, all_pairs, all_screen, endpoints = [], [], [], []
    for env in (2,3):
        theoretical = subset(paths,"main",env,1) if estimand == "main" else None
        for age in (range(1,6) if estimand == "main" else [4]):
            complete = subset(paths,estimand,env,age)
            for horizon in (1,2):
                rows = complete[complete.horizon.eq(horizon)]
                panels = {key:rows[rows.strategy.eq(key)].reset_index(drop=True) for key in CANDIDATES}
                base = panels["H0"]
                require(len(base)==len(origins)*N and not base.duplicated(KEYS).any()
                        and all(base[KEYS].equals(frame[KEYS]) for frame in panels.values()),
                        "Prespecified comparison keys differ")
                if theoretical is not None:
                    ref = theoretical[theoretical.horizon.eq(horizon)&theoretical.strategy.eq("H0")].reset_index(drop=True)
                    require(base[KEYS].equals(ref[KEYS]), "Theoretical comparator keys differ")
                    panels["through_origin_H0"] = ref
                dimensions = {"cohort":cohort,"estimand":estimand,"history_age":age,"environment_age":env,"horizon":horizon}
                regional = {}
                comparisons = {}
                for region, selection in strata(base):
                    positions = selection.index
                    if not len(positions):
                        continue
                    blocks = {key:frame.iloc[positions] for key,frame in panels.items()}
                    local = {key:metrics(frame) for key,frame in blocks.items()}
                    regional[region] = local
                    for strategy, values in local.items():
                        all_metrics.append({**dimensions,"strategy":strategy,"region":region,**values})
                    for strategy in CANDIDATES:
                        refs = ["H0"] if strategy in ("H0","H1") else ["H0","H1","H2"]
                        if "through_origin_H0" in panels:
                            refs += ["through_origin_H0"]
                        for ref in refs:
                            if strategy == ref and strategy != "H0":
                                continue
                            pair = comparison(blocks[strategy], blocks[ref])
                            comparisons[strategy,ref,region] = pair
                            anchor = local[ref]["joint_nll"]
                            all_pairs.append({**dimensions,"strategy":strategy,"reference":ref,"region":region,
                                "temporal_blocks":local[strategy]["target_week_blocks"],
                                "positive_response_rows":local[strategy]["positives"],
                                "relative_nll_difference": pair["difference"]/anchor if anchor != 0 else np.nan,**pair})
                    if region == "domain":
                        for strategy in SCHEDULES:
                            for (s0,s1), group in blocks[strategy].groupby(["endpoint_h0_support","endpoint_h1_support"]):
                                endpoints.append({**dimensions,"strategy":strategy,"endpoint_h0_support":s0,
                                    "endpoint_h1_support":s1,"rows":len(group),"mean_nll":group.joint_nll.mean(),
                                    "mean_expected_count":group.expected_count.mean(),
                                    "mean_h0_novelty":group.endpoint_h0_novelty.mean(),"mean_h1_novelty":group.endpoint_h1_novelty.mean()})
                for strategy in CANDIDATES:
                    local = regional["domain"]
                    a,b = local[strategy],local["H0"]
                    ci = comparisons[strategy,"H0","domain"]
                    failed, vals = assess(a,b,ci,age+horizon>=5,strategy)
                    reviews = []
                    for region in REGIONS:
                        if region not in regional:
                            reviews.append(region+":unavailable")
                            continue
                        value = regional[region][strategy]
                        if value["positives"]<20 or value["positive_weeks"]<4:
                            reviews.append(region+":sparse")
                        reg = comparisons[strategy,"H0",region]
                        if value["positives"]>=20 and value["positive_weeks"]>=4 and reg["difference"]>.005:
                            failed.append(region+":joint_nll")
                        if region in ("Mexico","U.S.-to-40N") and strategy not in SCHEDULES:
                            if value["extrapolative_share"]-regional[region]["H0"]["extrapolative_share"]>.05:
                                failed.append(region+":support")
                        if region in ("previously unoccupied","frontier") and value["brier"]-regional[region]["H0"]["brier"]>.002:
                            failed.append(region+":brier")
                        if reg["lower"]>0 and reg["difference"]>0:
                            reviews.append(region+":credible_harm")
                    if "through_origin_H0" in panels and comparisons[strategy,"through_origin_H0","domain"]["difference"]>.010:
                        reviews.append("through_origin_H0_gap")
                    all_screen.append({**dimensions,"strategy":strategy,"passes_predictive_screen":not failed,
                        "qualified_predictor_support":strategy not in SCHEDULES,
                        "failures":" | ".join(sorted(set(failed))),"reviews":" | ".join(sorted(set(reviews))),
                        "absolute_intercept_shift":abs(a["calibration_intercept"]-b["calibration_intercept"]),
                        **{name:value for name,value in vals.items()}})
    for name, data in [("metrics",all_metrics),("paired",all_pairs),("screen",all_screen),("endpoint-support",endpoints)]:
        pd.DataFrame(data).to_csv(root/f"{cohort}-{name}.csv",index=False)
    return pd.DataFrame(all_screen)


def run(root):
    inputs = read(root/"inputs.json")
    maps, manifests = {}, []
    worker = record(Path(__file__).with_name("archived.py"))
    strategy_code = record(Path(__file__).with_name("strategies.py"))
    interpretation = record(Path(__file__).with_name("preoutcome_interpretation.md"))
    for origin in ROSTER:
        completion = read(root/f"origin-{origin}/complete.json")
        require(completion["origin"] == origin and completion["inputs"] == record(root/"inputs.json")
                and completion["worker"] == worker and completion["strategy_code"] == strategy_code
                and completion["main_rows"] == 120*N
                and completion["secondary_rows"] == (24*N if origin in inputs["earlier_fit_cutoffs"] else 0),
                "Origin completion manifest differs")
        products = [verified(p["path"],p["sha256"]) for p in completion["products"]]
        maps[origin] = products[0]
        manifests.append((completion,products))
    dev = summarize(root,[maps[o] for o in COHORTS["development"]],COHORTS["development"],"development","main")
    ranks = sorted(((int(group.passes_predictive_screen.sum()),float(group.joint_nll.mean()),SCHEDULES[name],name)
                    for name,group in dev[dev.strategy.isin(SCHEDULES)].groupby("strategy")),
                   key=lambda row:(-row[0],row[1],row[2]))
    locked = ranks[0][3] if ranks[0][0] else None
    lock = root/"development-lock.json"
    lock_record = {"schedule_selected_for_assessment":locked,
        "ranking":[{"schedule":name,"passing_development_cells":passes,"mean_nll_difference":nll,"half_life":life}
                   for passes,nll,life,name in ranks],
        "development_screen":record(root/"development-screen.csv"),
        "interpretation":interpretation,"assessment_opened_at_lock":False}
    if lock.exists():
        require(read(lock) == lock_record, "Existing development lock differs")
    else:
        with lock.open("x", encoding="utf-8") as stream:
            json.dump(lock_record, stream, indent=2, allow_nan=False)
            stream.write("\n")
    roster = COHORTS["assessment"]
    assess_rows = summarize(root,[maps[o] for o in roster],roster,"assessment","main")
    earlier_rows = summarize(root,[maps[o] for o in roster],roster,"earlier-fit","earlier")
    spatial = pd.concat([pd.read_csv(p[1]) for _,p in manifests],ignore_index=True)
    spatial.to_csv(root/"spatial-by-origin.csv",index=False)
    pd.concat([pd.read_csv(p[2]) for _,p in manifests],ignore_index=True).to_csv(root/"range-violations-by-origin.csv",index=False)
    p5a.write_json(root/"evaluation-manifest.json",{"inputs":record(root/"inputs.json"),"development_lock":record(lock),"preoutcome_interpretation":interpretation,
        "main_rows":sum(m["main_rows"] for m,_ in manifests),"secondary_rows":sum(m["secondary_rows"] for m,_ in manifests),
        "summed_origin_seconds":sum(m["runtime_seconds"] for m,_ in manifests),
        "assessment_pass_counts":assess_rows.groupby("strategy").passes_predictive_screen.sum().astype(int).to_dict(),
        "earlier_fit_pass_counts":earlier_rows.groupby("strategy").passes_predictive_screen.sum().astype(int).to_dict(),
        "aggregate_products":[record(p) for p in sorted(root.glob("*.csv"))]})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
