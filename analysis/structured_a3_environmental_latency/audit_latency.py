"""Audit surviving environmental timing metadata without acquiring inputs."""
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess

PROJECT = Path("/project/disease_ecology")
REPO = Path(__file__).resolve().parents[2]
ENV = PROJECT / "cds-datagrab-output"
WEEK_RE = re.compile(r"_(\d{4}-W\d{2})\.tif\.json$")
FIELD = re.compile(r"(release|acqui|download|publish|arrival|available).*?(time|utc|_at|date)", re.I)


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        point = datetime.fromisoformat(value.replace(" UTC", "+00:00").replace("Z", "+00:00"))
    except ValueError:
        return None
    return point if point.tzinfo else point.replace(tzinfo=timezone.utc)


def monday(week):
    year, number = map(int, week.split("-W"))
    return date.fromisocalendar(year, number, 1)


def summary(values):
    if not values:
        return {"n": 0}
    return {"n": len(values), "min_days": min(values), "median_days": statistics.median(values), "max_days": max(values)}


def matched_timestamps(value):
    if isinstance(value, list):
        for item in value:
            yield from matched_timestamps(item)
    if isinstance(value, dict):
        for field, item in value.items():
            if isinstance(item, str) and FIELD.search(field) and parse_time(item):
                yield field
            elif isinstance(item, (dict, list)):
                yield from matched_timestamps(item)


def main(output):
    source = read(REPO / "analysis/structured_a3_data_refresh_2026w46/environmental_audit.json")
    production = ENV / "data/production"
    products, created = {}, {}
    for name, baseline in source["predictors"].items():
        weekly = production / name / "weekly"
        ident = baseline["w44_processing_spec"]
        coverage = {}
        processing_lags = []
        sample_units = set()
        for file in sorted(weekly.glob("*2026-W*.tif.json")):
            match = WEEK_RE.search(file.name)
            if not match:
                continue
            week = match[1]
            if week in coverage:
                raise ValueError(f"Duplicate {name} manifest in {week}")
            record = read(file)
            origin = monday(week)
            daily_dates = [(origin + timedelta(days=i)).isoformat() for i in range(7)]
            listed_paths = list(map(Path, record["selected_daily_paths"]))
            declared = record["selected_daily_sha256"]
            raster = file.with_suffix("")
            complete = (record["selected_daily_dates"] == daily_dates and len(listed_paths) == len(declared) == 7
                        and all(p.is_file() for p in listed_paths) and raster.is_file()
                        and record["week_id"] == week and record["variable_id"] == name
                        and all(record.get(k) == v for k, v in ident.items())
                        and sha(raster) == record["output_sha256"])
            if complete and week >= "2026-W45":
                complete = all(sha(p) == expected for p, expected in zip(listed_paths, declared))
                for path in listed_paths:
                    daily_sidecar = Path(str(path) + ".json")
                    if daily_sidecar.is_file():
                        unit = read(daily_sidecar).get("output_units")
                        if isinstance(unit,str):
                            sample_units.add(unit)
            finish = parse_time(record["created_utc"])
            lag = (finish - datetime.combine(origin + timedelta(days=7), datetime.min.time(), timezone.utc)).total_seconds()/86400
            if complete:
                processing_lags.append(lag)
                created.setdefault(week, {})[name] = finish
            coverage[week] = {"currently_complete": complete, "weekly_sidecar_created_utc": finish.isoformat(),
                              "days_after_week_closed": lag, "raster_sha256": record["output_sha256"],
                              "sidecar_sha256": sha(file)}
        late_daily = {}
        for w in (46,47,48,49):
            label = f"2026-W{w:02d}"
            days = {(monday(label)+timedelta(days=i)).isoformat() for i in range(7)}
            late_daily[label] = sorted(day for day in days if list((production/name/"daily").glob(f"*_{day}.tif")))
        products[name] = {"current_2026_week_count": sum(v["currently_complete"] for v in coverage.values()),
                          "surviving_product_creation_delay":summary(processing_lags),
                          "daily_dates_by_recent_week":late_daily,
                          "recent_weekly_status":{k:v for k,v in coverage.items() if k>="2026-W43"},
                          "recent_daily_output_units":sorted(sample_units),"weekly_statistic":ident["weekly_statistic"]}
    common = {week:max(v.values()) for week,v in created.items() if len(v)==len(products)}
    delays = [(finish-datetime.combine(monday(week)+timedelta(days=7),datetime.min.time(),timezone.utc)).total_seconds()/86400
              for week,finish in common.items()]
    portfolios = []
    recent_jobs = set()
    for path in sorted((ENV/"runs/production/_portfolio").glob("*/portfolio_manifest.json")):
        value = read(path)
        if value.get("status") in ("completed","success","succeeded") or "20261204" in path.parent.name:
            fields=("run_id","started_at","completed_at","status","requested_through","effective_requested_end",
                    "common_daily_end","incremental_work_start","incremental_work_end",
                    "incremental_complete_iso_week_count","cumulative_complete_iso_week_count")
            portfolios.append({"manifest_sha256":sha(path),**{k:value.get(k) for k in fields}})
            if "20261204" in path.parent.name:
                recent_jobs |= set(str(n) for n in value.get("source_job_ids",{}).values())
                recent_jobs |= set(str(n) for n in value.get("aggregation_job_ids",{}).values())
                if value.get("validation_job_id"):
                    recent_jobs.add(str(value["validation_job_id"]))
    metadata_fields = {}
    for path in (ENV/"runs/production").glob("*/*/*manifest.json"):
        if path.name not in ("run_manifest.json","request_manifest.json"):
            continue
        values = list(matched_timestamps(read(path)))
        for key in set(values):
            metadata_fields[key] = metadata_fields.get(key,0)+1
    stage = PROJECT/"STGNN-output/operational/structured-a3-2026w46"
    receipts = sorted(p.stem for p in (stage/"issue-receipts").glob("*.json"))
    latest = max(common) if common else None
    diagnostics = {}
    for issue in ("2026-W49","2026-W50"):
        age = (monday(issue)-monday(latest)).days//7 if latest else None
        diagnostics[issue] = {"physical_common_week":latest,"hypothetical_age":age,
                              "hypothetical_extrapolations":[age+h for h in (1,2,3)] if age is not None else [],
                              "has_production_issue_receipt":issue in receipts}
    slurm = []
    if recent_jobs:
        jobs = ",".join(sorted(x for x in recent_jobs if x.isnumeric()))
        slurm = subprocess.check_output(["sacct","-j",jobs,"-X","-n","-P","-o","JobID,JobName%80,State,Elapsed"],text=True).splitlines()
    result={"products":products,"current_common_week_count_2026":len(common),
            "latest_current_common_week":latest,"latest_current_common_creation":common[latest].isoformat() if latest else None,
            "surviving_common_product_creation_delay":summary(delays),
            "surviving_common_creation_delay_weeks":{k:round((v-datetime.combine(monday(k)+timedelta(days=7),datetime.min.time(),timezone.utc)).total_seconds()/86400,3) for k,v in sorted(common.items())},
            "portfolio_runs":portfolios,"provider_or_acquisition_timestamp_fields_found":metadata_fields,
            "recent_portfolio_scheduler_records":slurm,"retained_production_receipts":receipts,"diagnostic_issues":diagnostics,
            "production_selector_sha256":sha(PROJECT/"STGNN-production-config/atlas-production.yaml"),
            "provenance_note":"Lag from end of observation week to latest surviving sidecar creation. Reprocessing/backfill can change it. No file mtime is used. Run records describe local stages; they do not establish first provider release or hash-bound as-issued eligibility."}
    with output.open("x") as stream:
        json.dump(result,stream,indent=2)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    main(parser.parse_args().output)
