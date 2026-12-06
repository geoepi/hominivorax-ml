"""Aggregate the prespecified latency panel and render compact scientific figures."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from evaluate import PROXIES, ORIGINS, LABEL, N, p5a, read, require, verified

CASES = [(name, age) for name in PROXIES for age in (1,2,3,4)] + [("REALIZED_ENV",0)]
COHORTS = {"all": ORIGINS, "development": ORIGINS[:10], "assessment": ORIGINS[12:]}


def metrics(frame):
    values = p5a.all_metrics(frame)
    y = frame["observed_count"].to_numpy()
    values.update({"joint_nll":frame["joint_nll"].mean(),"conditional_nll":frame["conditional_nll"].mean(),
        "mean_novelty":frame["novelty"].mean(),"obs_to_expected":y.sum()/frame["expected_count"].sum(),
        "interval_coverage":((frame["low"]<=y)&(y<=frame["high"])).mean(),
        "interval_width":(frame["high"]-frame["low"]).mean(),
        "mean_abs_probability_change_vs_legacy":frame["abs_p_delta"].mean(),
        "mean_abs_expected_change_vs_legacy":frame["abs_expected_delta"].mean()})
    for label in ("SUPPORTED","CAUTION","EXTRAPOLATIVE"):
        values[label.lower()+"_share"]=frame["support_class"].eq(label).mean()
    return values


def summary_rows(frame, dims, with_strata):
    yield {**dims,"stratum_type":"all","stratum":"all",**metrics(frame)}
    if with_strata:
        for col, name in (("country_or_domain_region","geography"),("previously_occupied","frontier"),
                          ("distance_band","distance"),("support_class","support")):
            for label, group in frame.groupby(col,sort=True):
                if len(group):
                    yield {**dims,"stratum_type":name,"stratum":str(label),**metrics(group)}


def bootstrap(candidate, reference):
    pair = candidate.align(reference, join="inner")
    require(len(pair[0]) == len(candidate) == len(reference), "Paired target weeks differ")
    score = pair[0].to_numpy() - pair[1].to_numpy()
    rng = np.random.default_rng(20261029)
    draws = rng.choice(score, size=(199,len(score)), replace=True).mean(axis=1)
    return {"estimate":score.mean(),"lower":np.quantile(draws,.025),"upper":np.quantile(draws,.975),
            "target_week_blocks":len(score)}


def main(root):
    paths = {o: root/"origins"/o for o in ORIGINS}
    provenance = [read(folder/"complete.json") for folder in paths.values()]
    for item, folder in zip(provenance,paths.values()):
        for name,digest in item["artifacts"].items():
            verified(folder/name,digest)
        require(item["row_count"]==63*N and item["origin"]==item["training_cutoff"], "Origin pairing or fit cutoff differs")
    metrics_rows, origin_rows, block = [],[],{}
    paired_keys = None
    for proxy,age in CASES:
        f = pd.concat([pd.read_parquet(paths[o]/"predictions.parquet",filters=[("proxy","=",proxy),("age","=",age)])
                       for o in ORIGINS],ignore_index=True)
        keys = f[["origin","horizon","model_node_id","target_week","observed_count"]]
        require(len(keys)==len(ORIGINS)*3*N and not keys[["origin","horizon","model_node_id"]].duplicated().any(),
                "Incomplete or duplicated evaluation panel")
        if paired_keys is None:
            paired_keys=keys.copy()
        else:
            require(keys.equals(paired_keys),"Unpaired scenario records")
        for (origin,h), group in f.groupby(["origin","horizon"],sort=True):
            origin_rows.extend(summary_rows(group,{"origin":origin,"proxy":proxy,"age":age,"horizon":h},False))
        for cohort, origins in COHORTS.items():
            for h in (1,2,3):
                group=f[f["origin"].isin(origins) & f["horizon"].eq(h)]
                dims={"cohort":cohort,"proxy":proxy,"age":age,"horizon":h}
                metrics_rows.extend(summary_rows(group,dims,True))
                block[cohort,proxy,age,h]=group.groupby("target_week")["joint_nll"].mean()
    table=pd.DataFrame(metrics_rows)
    all_rows=table[table["stratum_type"].eq("all")].set_index(["cohort","proxy","age","horizon"])
    frontier=table[table["stratum_type"].eq("frontier")&table["stratum"].eq("False")].set_index(["cohort","proxy","age","horizon"])
    comparisons=[]
    for cohort in COHORTS:
        for proxy,age in CASES:
            if proxy=="REALIZED_ENV":
                continue
            for h in (1,2,3):
                key=(cohort,proxy,age,h)
                current=all_rows.loc[key]
                for ref,ref_age in (("E0-DYNAMIC",1),("REALIZED_ENV",0), *((("E1-DYNAMIC",age),) if proxy.startswith("E1W") else ())):
                    ref_key=(cohort,ref,ref_age,h)
                    before=all_rows.loc[ref_key]
                    counts=current["n"]/before["n"]
                    strict={
                        "brier_increase":(current["brier"]-before["brier"],.002),
                        "relative_ap_loss":((before["auprc"]-current["auprc"])/before["auprc"],.05),
                        "abs_calibration_intercept_change":(abs(current["calibration_intercept"]-before["calibration_intercept"]),.05),
                        "expected_count_mae_increase":(current["full_expected_mae"]-before["full_expected_mae"],.02),
                        "conditional_mae_increase":(current["conditional_mae"]-before["conditional_mae"],.10),
                        "frontier_brier_increase":(frontier.loc[key]["brier"]-frontier.loc[ref_key]["brier"],.002),
                        "extrapolative_share_increase":(current["extrapolative_share"]-before["extrapolative_share"],.05),
                    }
                    ci=bootstrap(block[key],block[ref_key])
                    failures=[name for name,(value,limit) in strict.items() if not np.isfinite(value) or value>limit]
                    if counts<.99:
                        failures.append("paired_coverage")
                    if ci["upper"]>.005:
                        failures.append("joint_nll_upper")
                    comparisons.append({"cohort":cohort,"proxy":proxy,"age":age,"horizon":h,"reference":ref,
                        "reference_age":ref_age,"paired_coverage":counts,"strict_pass":not failures,
                        "failed_bounds":"; ".join(failures),**{name:value for name,(value,_) in strict.items()},
                        **{f"joint_nll_{name}":value for name,value in ci.items()}})
    comparison=pd.DataFrame(comparisons)
    screening=[]
    for proxy in PROXIES:
        rows=comparison[(comparison["cohort"]=="assessment")&(comparison["proxy"]==proxy)
                        &(comparison["reference"].isin(["E0-DYNAMIC","REALIZED_ENV"]))]
        maximum=0
        for age,group in rows.groupby("age",sort=True):
            passed=bool(len(group)==6 and group["strict_pass"].all())
            if passed and age==maximum+1:
                maximum=int(age)
            screening.append({"proxy":proxy,"age":int(age),"all_horizons_both_references_pass":passed,
                "tested_comparisons":len(group),"failed_bounds":sorted({x for s in group["failed_bounds"] for x in s.split("; ") if x})})
        screening[-1]["contiguous_numerical_age_cap"]=maximum
    env=pd.concat([pd.read_csv(folder/"environment_errors.csv") for folder in paths.values()])
    spatial=pd.concat([pd.read_csv(folder/"spatial_residuals.csv") for folder in paths.values()])
    env_summary=env.groupby(["proxy","age","horizon","extrapolation","predictor"],as_index=False)[
        ["bias","mae","rmse","mean_standardized_error","sd_proxy_standardized","sd_realized_standardized"]].mean()
    final=root/"aggregate"
    require(not final.exists(), "Aggregate outputs already complete")
    results=root/"aggregate.part"
    results.mkdir(exist_ok=True)
    for name, data in (("performance.csv",table),("by_origin.csv",pd.DataFrame(origin_rows)),
                       ("paired.csv",comparison),("environment_error_by_origin.csv",env),("environment_error.csv",env_summary),
                       ("residual_spatial.csv",spatial)):
        p5a.write_csv(results/name,data)
    p5a.write_json(results/"numerical_screen.json",{"evidence":LABEL,"rows":len(ORIGINS)*len(CASES)*N*3,
        "selection_pending_scientific_assessment":True,"operational_age_cap_assigned":False,
        "chronological_origin_cohorts":COHORTS,"screening":screening,"origin_manifests":provenance})
    repo = Path(__file__).resolve().parents[2]
    render = Path(__file__).with_name("render_figures.R").resolve()
    subprocess.run(["bash", "-lc", 'source hpc/env_r.sh && Rscript --vanilla "$1" "$2"',
                    "render_figures", str(render), str(results.resolve())], cwd=repo, check=True)
    p5a.write_json(results/"artifact_hashes.json",{path.name:p5a.sha256_file(path) for path in sorted(results.iterdir())})


def figures(out,table,paired,env):
    def save(fig,name):
        fig.tight_layout()
        fig.savefig(out/f"{name}.svg",metadata={"Date":None})
        plt.close(fig)

    assessed=table[(table["cohort"]=="assessment") & (table["proxy"]!="REALIZED_ENV")]
    whole=assessed[assessed["stratum_type"]=="all"]
    fig,axes=plt.subplots(1,3,figsize=(11,3.5),sharey=True)
    for h,ax in zip((1,2,3),axes):
        for proxy,color in COLORS.items():
            x=whole[(whole["horizon"]==h)&(whole["proxy"]==proxy)].sort_values("age")
            ax.plot(x["age"],x["joint_nll"],"o-",color=color,label=proxy)
        ax.set(title=f"Horizon {h}",xlabel="Environmental age (weeks)",xticks=[1,2,3,4])
    axes[0].set_ylabel("Joint hurdle NLL")
    axes[-1].legend(fontsize=7)
    save(fig,"loss_by_environmental_age")
    fig,axes=plt.subplots(1,4,figsize=(13,3.7),sharey=True)
    for age,ax in zip((1,2,3,4),axes):
        for proxy,color in COLORS.items():
            x=whole[(whole["age"]==age)&(whole["proxy"]==proxy)].sort_values("horizon")
            ax.plot(x["horizon"],x["joint_nll"],"o-",color=color,label=proxy)
        ax.set(title=f"Age {age} weeks",xlabel="Forecast horizon (weeks)",xticks=[1,2,3])
    axes[0].set_ylabel("Joint hurdle NLL")
    axes[-1].legend(fontsize=7)
    save(fig,"loss_by_forecast_horizon")
    change=paired[(paired["cohort"]=="assessment")&(paired["reference"]=="E0-DYNAMIC")]
    pivot=change.pivot(index="proxy",columns=["age","horizon"],values="joint_nll_estimate")
    fig,ax=plt.subplots(figsize=(10,3.3))
    limit=max(abs(pivot.to_numpy()).max(),.001)
    im=ax.imshow(pivot,aspect="auto",cmap="RdBu_r",vmin=-limit,vmax=limit)
    ax.set(xticks=np.arange(len(pivot.columns)),xticklabels=[f"d{d} h{h}" for d,h in pivot.columns],
           yticks=np.arange(len(pivot.index)),yticklabels=pivot.index,title="Paired mean joint NLL change from legacy E0")
    fig.colorbar(im,ax=ax)
    save(fig,"proxy_age_horizon_heatmap")
    fig,axes=plt.subplots(1,2,figsize=(9,3.7))
    for proxy,color in COLORS.items():
        x=whole[(whole["horizon"]==3)&(whole["proxy"]==proxy)].sort_values("age")
        for ax,field,label in zip(axes,["calibration_intercept","extrapolative_share"],
                                 ["Calibration intercept","Extrapolative share"]):
            ax.plot(x["age"],x[field],"o-",color=color,label=proxy)
            ax.set(xlabel="Environmental age at h = 3",ylabel=label,xticks=[1,2,3,4])
    axes[-1].legend(fontsize=7)
    save(fig,"calibration_and_support")
    fig,axes=plt.subplots(1,3,figsize=(11,3.7),sharey=True)
    frontier=assessed[(assessed["stratum_type"]=="frontier")&(assessed["stratum"]=="False")]
    for h,ax in zip((1,2,3),axes):
        for proxy,color in COLORS.items():
            x=frontier[(frontier["horizon"]==h)&(frontier["proxy"]==proxy)].sort_values("age")
            ax.plot(x["age"],x["joint_nll"],"o-",color=color,label=proxy)
        ax.set(title=f"Horizon {h}",xlabel="Environmental age (weeks)",xticks=[1,2,3,4])
    axes[0].set_ylabel("Previously unoccupied cells, joint NLL")
    axes[-1].legend(fontsize=7)
    save(fig,"frontier_loss")
    names=list(env["predictor"].unique())
    fig,axes=plt.subplots(3,4,figsize=(13,8))
    for name,ax in zip(names,axes.flat):
        for proxy,color in COLORS.items():
            x=env[(env["predictor"]==name)&(env["proxy"]==proxy)].groupby("extrapolation")["rmse"].mean()
            ax.plot(x.index,x.values,"o-",lw=1,ms=2,color=color,label=proxy)
        ax.set(title=name,xticks=range(2,8),xlabel="Extrapolation (weeks)",ylabel="RMSE in predictor units")
        ax.title.set_fontsize(9)
    axes.flat[-1].legend(fontsize=6)
    save(fig,"extrapolation_environment_error")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    main(parser.parse_args().output)
