"""Frozen history strategies and hurdle predictions for diagnostics only."""

from datetime import timedelta

import numpy as np
import pandas as pd
from scipy.special import expit

from stage_a import p6, contract

H0 = p6.H0_TARGET_RELATIVE
H1 = p6.H1_LAST_AVAILABLE
H2 = "H2_SPATIAL_PERSISTENCE_ADVANCING_RECENCY_V1"
H3 = "H3_ATTENUATED_HISTORY_LINK_V1"
POLICY = "LATEST_AUTHENTICATED_RECORDED_HISTORY_V1"
UNQUALIFIED = "UNQUALIFIED_H3_PREDICTOR_SPACE"
SCHEDULES = {"H3-A": 2, "H3-B": 4, "H3-C": 6}
PROXIES = {"H0": H0, "H1": H1, "H2": H2, **dict.fromkeys(SCHEDULES, H3)}
THETA = 0.7018903965556372
RECENCY = 2
LOCAL_AVAILABLE = 5


def state_age(cutoff, targets):
    reference = p6.instances.monday(cutoff) + timedelta(weeks=1)
    days = [(p6.instances.monday(target) - reference).days for target in targets]
    p6.require(all(d >= 0 and d % 7 == 0 for d in days), "Target precedes the history reference")
    return np.asarray(days) // 7


def hybrid(persistent, ages):
    p6.require(persistent.ndim == 3 and persistent.shape[-1] == 6
               and len(ages) == len(persistent) and np.all(np.asarray(ages) >= 0),
               "Invalid persistent history or target ages")
    result = persistent.copy()
    observed = persistent[:, :, LOCAL_AVAILABLE] == 1
    # Advance the observed descriptor on its original weekly scale.
    recency = result[:, :, RECENCY]
    increments = np.broadcast_to(np.asarray(ages)[:, None], observed.shape)
    recency[observed] = np.log1p(np.rint(np.expm1(recency[observed])) + increments[observed])
    return result


def beta(fit):
    return np.asarray([fit["occurrence_coefficients"], fit["count_coefficients"]], float)


def linear_predictors(z, coefficients):
    design = np.column_stack([np.ones(len(z)), z])
    return np.column_stack([design @ component for component in coefficients])


def attenuation(ages, name):
    return np.exp2(-np.asarray(ages, dtype=float) / SCHEDULES[name])


def attenuate(h0, h1, weight):
    weight = np.asarray(weight)[..., None]
    p6.require(h0.shape == h1.shape and np.all((weight >= 0) & (weight <= 1)), "Invalid link endpoints")
    return np.where(weight == 1, h1, h0 + weight * (h1 - h0))


def inverse_hurdle(link):
    probability = expit(np.clip(link[:, 0], -40, 40))
    mu = np.exp(np.clip(link[:, 1], -20, 20))
    positive_mass = np.maximum(-np.expm1(THETA * (np.log(THETA) - np.log(THETA + mu))), 1e-12)
    return probability, mu / positive_mass, mu


def dated_history(classified, generation):
    dates = pd.to_datetime(classified["date"], utc=True, errors="raise")
    p6.require(dates.notna().all(), "Missing observation dates in authenticated classification")
    utc_generation = pd.Timestamp(generation)
    p6.require(utc_generation.tzinfo is not None, "Generation requires an explicit time zone")
    day = utc_generation.tz_convert("UTC").normalize()
    p6.require(dates.lt(day).all(), "An observation date is not provably before the generation day")
    iso = dates.dt.isocalendar()
    expected_weeks = iso.year.astype(str) + "-W" + iso.week.astype(str).str.zfill(2)
    p6.require(expected_weeks.eq(classified.iso_week).all(), "Date and ISO occurrence week disagree")
    return dates


def latest_recorded_history(fit, receipts, generation, target_weeks):
    """Resolve a separately authenticated diagnostic vintage and keep role-specific clocks."""
    eligible = [receipt for receipt in receipts if contract.utc(receipt["available_at_utc"]) <= generation
                and contract.utc(receipt["created_at_utc"]) <= generation]
    p6.require(bool(eligible), "No authenticated observation receipt available at generation")
    available = max(eligible, key=lambda receipt: contract.utc(receipt["source_available_at_utc"]))["source_available_at_utc"]
    recent = [receipt for receipt in eligible if receipt["source_available_at_utc"] == available]
    p6.require(all(receipt["source"] == recent[0]["source"]
                   and receipt["classification"] == recent[0]["classification"] for receipt in recent),
               "Latest release timestamp is ambiguous")
    row = max(recent, key=lambda receipt: contract.utc(receipt["available_at_utc"]))
    from stage_a import shadow
    shadow.validate_history_artifacts(fit, row, prospective=True)
    classified = pd.read_parquet(contract.checked_file(row["classification"]))
    dates = dated_history(classified, generation)
    latest_date = dates.max().date()
    cutoff = p6.week(latest_date)
    p6.require(cutoff == row["latest_observed_week"]
               and p6.instances.monday(cutoff) < p6.instances.monday(min(target_weeks)),
               "Latest recorded week overlaps a target or differs from the receipt")
    start = p6.instances.monday(cutoff)
    completed = cutoff if latest_date.weekday() == 6 else p6.week(start - timedelta(weeks=1))
    return {"input_policy": POLICY, "latest_observed_week": cutoff,
            "latest_calendar_week_elapsed_through_last_record": completed,
            "latest_verified_reporting_complete_week": row.get("latest_verified_reporting_complete_week"),
            "partial_observed_calendar_week": latest_date.weekday() != 6,
            "latest_observation_date": latest_date.isoformat(),
            "source_available_at_utc": row["source_available_at_utc"],
            "classification_available_at_utc": row["available_at_utc"],
            "duplicate_disposition": row["duplicate_disposition"],
            "reporting_limitations": row["reporting_limitations"],
            "coverage_status": "SOURCE_SNAPSHOT_ONLY_REPORTING_COVERAGE_UNCERTIFIED"}, classified
