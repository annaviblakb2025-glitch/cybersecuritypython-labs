import math
import re
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from labs.lab05.parsing import RAW_COLUMNS

VALID_GROUPS = {"group-1", "group-2", "group-3", "group-4"}
MISSING_Y = {"", "—"}
NUMBER_RE = re.compile(r"^-?\d+(?:[.,]\d+)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MIN_PAIRS = 3


class CalculationError(RuntimeError):
    """Помилка обчислення (NaN, нескінченність, порушений баланс)."""


class NoCleanRowsError(RuntimeError):
    """Після очищення не лишилось придатних рядків."""


def _to_number(text: str, name: str):
    """Повертає (число, None) або (None, причина)."""
    text = text.strip()
    if not NUMBER_RE.match(text):
        return None, f"{name}: неправильний числовий текст '{text}'"
    value = float(text.replace(",", "."))
    if not math.isfinite(value):
        return None, f"{name}: нескінченне значення"
    if value < 0:
        return None, f"{name}: від'ємне значення '{text}'"
    return value, None


def _check_row(row: dict):
    if not row["record_id"].strip():
        return "record_id порожній", None, None, None
    observed = row["observed_at"].strip()
    parsed_date = None
    if DATE_RE.match(observed):
        try:
            parsed_date = date.fromisoformat(observed)
        except ValueError:
            parsed_date = None
    if parsed_date is None:
        return f"observed_at: неправильна дата '{observed}'", None, None, None

    if row["group"].strip() not in VALID_GROUPS:
        return f"group: невідома група '{row['group']}'", None, None, None

    x_value, reason = _to_number(row["x"], "x")
    if reason:
        return reason, None, None, None

    y_text = row["y"].strip()
    y_value = float("nan")
    if y_text not in MISSING_Y:
        y_value, reason = _to_number(y_text, "y")
        if reason:
            return reason, None, None, None
    return "", parsed_date, x_value, y_value


def clean_data(raw: pd.DataFrame):
    checked = raw.copy()
    reasons, dates, xs, ys = [], [], [], []
    for row in raw.to_dict("records"):
        reason, parsed_date, x_value, y_value = _check_row(row)
        reasons.append(reason)
        dates.append(parsed_date)
        xs.append(x_value)
        ys.append(y_value)
    checked["reason"] = reasons
    checked["_date"] = dates
    checked["_x"] = xs
    checked["_y"] = ys

    is_valid = checked["reason"] == ""
    rejected = checked.loc[~is_valid, RAW_COLUMNS + ["reason"]].reset_index(drop=True)
    valid = checked[is_valid]
    unique = valid.drop_duplicates(subset="record_id", keep="first")

    clean = pd.DataFrame(
        {
            "source_file": unique["source_file"],
            "card_index": unique["card_index"].astype(int),
            "record_id": unique["record_id"],
            "observed_at": pd.to_datetime(unique["_date"]),
            "group": unique["group"].str.strip(),
            "x": unique["_x"].astype(float),
            "y": unique["_y"].astype(float),
        }
    ).reset_index(drop=True)

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": int(len(valid) - len(unique)),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    if quality["raw_count"] != (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    ):
        raise CalculationError("raw_count != rejected + duplicates + clean")
    return clean, rejected, quality


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    grouped = clean.groupby("group").agg(
        rows=("record_id", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
        above_count=("y", lambda s: int((s >= threshold).sum())),
    )
    grouped["missing_y"] = grouped["rows"] - grouped["known_y"]
    grouped = grouped.sort_index().reset_index()
    return grouped[
        ["group", "rows", "known_y", "missing_y", "mean_y", "median_y", "above_count"]
    ]


def numpy_summary(clean: pd.DataFrame) -> dict:
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    mean_y = float(np.mean(values))
    std_y = float(np.std(values, ddof=0))
    if not (math.isfinite(mean_y) and math.isfinite(std_y)):
        raise CalculationError("середнє або стандартне відхилення не є скінченним")
    return {"mean_y": mean_y, "std_y": std_y}


def pearson_result(x: pd.Series, y: pd.Series) -> dict:
    mask = x.notna() & y.notna()
    xs = x[mask].to_numpy(dtype=float)
    ys = y[mask].to_numpy(dtype=float)
    pairs = int(mask.sum())
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}
    if np.ptp(xs) == 0 or np.ptp(ys) == 0:
        return {"pairs": pairs, "r": None, "status": "constant_input"}
    r_value = float(pearsonr(xs, ys).statistic)
    if not math.isfinite(r_value):
        raise CalculationError("коефіцієнт кореляції не є скінченним")
    return {"pairs": pairs, "r": r_value, "status": "ok"}


def build_summary(clean, quality, variant: int, threshold: float) -> dict:
    by_group = {
        name: pearson_result(part["x"], part["y"])
        for name, part in sorted(clean.groupby("group"))
    }
    return {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary(clean),
        "correlation": {
            "overall": pearson_result(clean["x"], clean["y"]),
            "by_group": by_group,
        },
    }
