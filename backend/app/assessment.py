"""Optional project-reviewed sensor ranges for non-safety use comparisons."""

import json
import os
from typing import Any


PURPOSES = (
    ("aquatic", "Aquatic use"),
    ("agricultural", "Agricultural use (irrigation or gardening)"),
    ("household", "Household non-drinking use"),
)
METRICS = ("temperature_c", "tds_ppm", "turbidity_ntu")
METRIC_LABELS = {
    "temperature_c": "Temperature",
    "tds_ppm": "TDS",
    "turbidity_ntu": "Turbidity",
}
METRIC_UNITS = {"temperature_c": "°C", "tds_ppm": "ppm", "turbidity_ntu": "NTU"}


def finite_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def configured_assessment_rules() -> dict[str, dict[str, dict[str, float]]]:
    """Read reviewed ranges without supplying regulatory or safety defaults."""
    raw = os.getenv("ASSESSMENT_RULES_JSON", "").strip()
    if not raw:
        return {}
    try:
        decoded = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(decoded, dict):
        return {}

    rules: dict[str, dict[str, dict[str, float]]] = {}
    for purpose, _ in PURPOSES:
        purpose_rules = decoded.get(purpose)
        if not isinstance(purpose_rules, dict):
            continue
        validated: dict[str, dict[str, float]] = {}
        for metric in METRICS:
            limits = purpose_rules.get(metric)
            if not isinstance(limits, dict):
                continue
            minimum = finite_number(limits.get("minimum"))
            maximum = finite_number(limits.get("maximum"))
            if minimum is not None and maximum is not None and minimum < maximum:
                validated[metric] = {"minimum": minimum, "maximum": maximum}
        if validated:
            rules[purpose] = validated
    return rules


def compare_values(
    values: dict[str, Any],
    *,
    rules: dict[str, dict[str, dict[str, float]]] | None = None,
    require_all_metrics: bool = False,
) -> dict[str, Any]:
    """Compare sensor values with configured ranges and report each use separately."""
    configured = configured_assessment_rules() if rules is None else rules
    purpose_results = []
    eligible = []
    unavailable_purposes = []
    for purpose, label in PURPOSES:
        purpose_rules = configured.get(purpose, {})
        if set(purpose_rules) != set(METRICS):
            purpose_results.append({
                "key": purpose,
                "label": label,
                "status": "criteria_unavailable",
                "reason": "Complete reviewed ranges for temperature, calibrated TDS, and calibrated turbidity are required.",
                "criteria": purpose_rules,
                "checks": [],
            })
            unavailable_purposes.append(purpose)
            continue

        checks = []
        missing = []
        for metric, limits in purpose_rules.items():
            raw = values.get(metric)
            value = finite_number(raw.get("value")) if isinstance(raw, dict) else finite_number(raw)
            available = value is not None
            if isinstance(raw, dict):
                available = available and raw.get("available", raw.get("valid", True)) is True
                if metric in {"tds_ppm", "turbidity_ntu"}:
                    quality = raw.get("data_quality") or raw.get("calibration_status")
                    available = available and quality == "calibrated"
            if not available:
                missing.append(METRIC_LABELS[metric])
                continue
            matches = limits["minimum"] <= value <= limits["maximum"]
            checks.append({
                "metric": metric,
                "label": METRIC_LABELS[metric],
                "unit": METRIC_UNITS[metric],
                "value": value,
                "minimum": limits["minimum"],
                "maximum": limits["maximum"],
                "matches": matches,
            })

        if missing:
            purpose_results.append({
                "key": purpose,
                "label": label,
                "status": "insufficient_data",
                "reason": "A required valid or calibrated forecast is unavailable: " + ", ".join(missing) + ".",
                "criteria": purpose_rules,
                "checks": checks,
            })
            continue

        within = all(check["matches"] for check in checks)
        status = "within_reference_range" if within else "outside_reference_range"
        reason = (
            "All configured sensor ranges match."
            if within else "One or more predicted values are outside the configured ranges."
        )
        purpose_results.append({
            "key": purpose,
            "label": label,
            "status": status,
            "reason": reason,
            "criteria": purpose_rules,
            "checks": checks,
        })
        eligible.append(purpose)

    matching_uses = [item["key"] for item in purpose_results if item["status"] == "within_reference_range"]
    required_values_available = all(
        (
            raw.get("available", raw.get("valid", True)) is True
            and finite_number(raw.get("value")) is not None
            and (
                metric not in {"tds_ppm", "turbidity_ntu"}
                or (raw.get("data_quality") or raw.get("calibration_status")) == "calibrated"
            )
        ) if isinstance((raw := values.get(metric)), dict)
        else finite_number(raw) is not None
        for metric in METRICS
    )
    if require_all_metrics and not required_values_available:
        overall_status = "insufficient_data"
        overall_reason = "A forecast for each calibrated sensor parameter is required for an overall comparison."
    elif not eligible:
        overall_status = "criteria_unavailable"
        overall_reason = "No complete reviewed ranges are configured for any possible use."
    elif matching_uses:
        overall_status = "matches_configured_ranges"
        overall_reason = "Predicted values are within configured ranges for one or more listed uses."
    else:
        overall_status = "outside_configured_ranges"
        overall_reason = "Predicted values do not match the configured ranges for the assessed uses."

    return {
        "status": overall_status,
        "reason": overall_reason,
        "possible_uses": matching_uses,
        "purpose_assessments": purpose_results,
        "criteria_source": "ASSESSMENT_RULES_JSON",
        "drinking_water_safety_assessed": False,
    }


def assess_recent_averages(
    averages: dict[str, Any],
    *,
    rules: dict[str, dict[str, dict[str, float]]] | None = None,
    minimum_samples: int = 3,
) -> list[dict[str, Any]]:
    """Apply configured ranges to recent averages only when enough valid data exists."""
    configured = configured_assessment_rules() if rules is None else rules
    values: dict[str, dict[str, Any]] = {}
    for metric in METRICS:
        item = averages.get(metric)
        if not isinstance(item, dict):
            values[metric] = {"value": None, "valid": False}
            continue
        samples = item.get("valid_samples")
        quality = item.get("data_quality") or item.get("calibration_status")
        if not isinstance(samples, int) or samples < minimum_samples:
            values[metric] = {"value": None, "valid": False, "data_quality": quality}
            continue
        values[metric] = {
            "value": item.get("average", item.get("value")),
            "valid": True,
            "data_quality": quality,
        }

    comparison = compare_values(values, rules=configured)
    return comparison["purpose_assessments"]
