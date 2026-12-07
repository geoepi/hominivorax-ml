"""Prepare canonical cell geometry keys and restricted W50 maps on Atlas."""

import argparse
from pathlib import Path

import pandas as pd
import stage_a as original
from stage_a import p6, read, record, require, shadow, verified
from stage_b import p5a
from w50 import ARTIFACTS_SHA, PRIOR

REGIONS = {"MEXICO_TEXAS_BORDER_CORRIDOR": (-107.5, -96, 24, 33),
           "US_MEXICO_BORDER_CORRIDOR": (-118, -96, 24, 35)}


def run(stage, output):
    original.frozen_identities()
    source = read(stage/"stage-a.json")
    previous = read(verified({"path":str(PRIOR/"artifact-manifest.json"),"sha256":ARTIFACTS_SHA},PRIOR,"H1 manifest"))
    protected = {entry["path"]:entry for entry in previous["artifacts"]}
    current = {entry["path"]:entry for entry in source["products"]}
    _, fit, active = shadow.active_model(shadow.ATLAS_SELECTOR)
    require(active["model_sha256"] == source["model"]["model_sha256"], "Cartography fit identity changed")
    nodes = p6.fullfit.validate_nodes(pd.read_parquet(p6.instances.source_path(fit,"nodes")))
    raster = verified(fit.data["canonical_mask"],fit.manifest_path.parent,"canonical mask")
    output.mkdir(mode=0o750)
    restricted = output/"map-inputs"
    restricted.mkdir(mode=0o700)
    nodes[["model_node_id","raster_cell","lon","lat"]].to_csv(restricted/"nodes.csv",index=False)
    masks = {name:nodes.loc[nodes.lon.between(w,e)&nodes.lat.between(s,n),"model_node_id"]
             for name,(w,e,s,n) in REGIONS.items()}
    require(len(masks["MEXICO_TEXAS_BORDER_CORRIDOR"])==1689,"Cartographic focal membership changed")
    maps, regional = [], []
    for cutoff in original.CUTOFFS:
        for strategy in ("H0","H1","H2","H3-A","H3-B","H3-C"):
            relative = f"restricted/{strategy}-{cutoff[-3:]}.parquet"
            path = (verified(protected[relative],PRIOR,"prior W50 prediction") if strategy in ("H0","H1")
                    else verified(current[str(stage/relative)],stage,"W50 candidate prediction"))
            frame = pd.read_parquet(path,columns=["model_node_id","target_week","p_occurrence","expected_count",
                                                  "conditional_count_mean","support_class"])
            require(len(frame)==20074 and not frame.duplicated(["target_week","model_node_id"]).any(),
                    "Map prediction keys differ")
            if strategy in ("H0","H1","H2","H3-B") and cutoff in ("2026-W46","2026-W49"):
                maps.append(frame.assign(cutoff=cutoff,strategy=strategy))
            for name,ids in masks.items():
                for target, sub in frame[frame.model_node_id.isin(ids)].groupby("target_week"):
                    regional.append({"region":name,"cells":len(sub),"cutoff":cutoff,"target_week":target,
                        "strategy":strategy,"expected_positive_cells":sub.p_occurrence.sum(),
                        "expected_detections":sub.expected_count.sum(),
                        "extrapolative_share":None if strategy.startswith("H3") else sub.support_class.eq("EXTRAPOLATIVE").mean()})
    pd.concat(maps,ignore_index=True).to_csv(restricted/"predictions.csv",index=False)
    pd.DataFrame(regional).to_csv(output/"regional-totals.csv",index=False)
    (restricted/"canonical-mask.txt").write_text(str(raster)+"\n")
    p5a.write_json(output/"geometry-manifest.json",{"classification":source["classification"],"raster":record(raster),
        "boundaries":record(original.BOUNDARY),"history_experiment":record(stage/"stage-a.json"),
        "regions":{key:{"bbox":value,"cells":len(masks[key])} for key,value in REGIONS.items()},
        "map_inputs":[record(path) for path in sorted(restricted.iterdir())]})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.stage,args.output)
