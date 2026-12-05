import json

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import main as main_module
from labs.lab05.analysis import (
    build_summary,
    clean_data,
    group_summary,
    numpy_summary,
    pearson_result,
)
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page


def card(rid, day, group, x, y):
    return (
        f'<article class="measurement" data-id="{rid}"><h2>Obs <span>1</span></h2>'
        f'<time datetime="{day}">Date: {day}</time>'
        f'<span class="group"> {group} </span><span class="x"> {x} </span>'
        f'<span class="y"> {y} </span></article>'
    )


def page(cards):
    return (
        "<html><body><p>Службовий текст 999</p>"
        '<article class="measurement" data-id="OUT"><span class="x">1</span></article>'
        f'<main id="measurements">{"".join(cards)}</main></body></html>'
    )


def raw_frame(rows):
    base = {
        "source_file": "page_1.html",
        "record_id": "A",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "1",
        "y": "10",
    }
    data = [{**base, "card_index": i + 1, **row} for i, row in enumerate(rows)]
    return pd.DataFrame(data, columns=RAW_COLUMNS)


def test_parse_page_skips_outside_container():
    records = parse_page(page([card("V-1", "2026-10-19", "group-1", "3", "5,5")]), "p")
    assert len(records) == 1
    assert records[0]["record_id"] == "V-1"
    assert records[0]["y"] == "5,5"
    assert records[0]["card_index"] == 1


def test_parse_page_structure_error():
    with pytest.raises(PageStructureError):
        parse_page("<html><body></body></html>", "p")


def test_cleaning_decimal_comma_missing_and_bad_y():
    raw = raw_frame(
        [
            {"record_id": "1", "y": "12,5"},
            {"record_id": "2", "y": "—"},
            {"record_id": "3", "y": "abc"},
            {"record_id": "4", "y": ""},
        ]
    )
    clean, rejected, quality = clean_data(raw)
    assert clean["y"].iloc[0] == pytest.approx(12.5)
    assert list(clean["record_id"]) == ["1", "2", "4"]
    assert quality["missing_y_count"] == 2
    assert list(rejected["record_id"]) == ["3"]
    assert rejected["reason"].iloc[0] != ""


def test_cleaning_rejects_bad_fields():
    raw = raw_frame(
        [
            {"record_id": "1", "observed_at": "2026-02-30"},
            {"record_id": "2", "group": "group-9"},
            {"record_id": "3", "x": "-4"},
            {"record_id": "4", "x": "nan"},
            {"record_id": " ", "x": "1"},
        ]
    )
    clean, _, quality = clean_data(raw)
    assert clean.empty
    assert quality["rejected_count"] == 5


def test_duplicates_keep_first_and_balance():
    raw = raw_frame(
        [
            {"record_id": "A", "y": "10"},
            {"record_id": "A", "y": "99", "source_file": "page_2.html"},
            {"record_id": "B", "y": "bad"},
        ]
    )
    clean, _, quality = clean_data(raw)
    assert len(clean) == 1
    assert clean["y"].iloc[0] == 10
    assert quality["duplicate_count"] == 1
    assert quality["raw_count"] == 3
    assert quality["rejected_count"] == 1


def test_control_example():
    raw = raw_frame(
        [
            {"record_id": "1", "x": "1", "y": "10"},
            {"record_id": "2", "x": "2", "y": ""},
            {"record_id": "3", "x": "3", "y": "30"},
        ]
    )
    clean, _, quality = clean_data(raw)
    groups = group_summary(clean, 30)
    row = groups.iloc[0]
    assert (row["rows"], row["known_y"], row["missing_y"]) == (3, 2, 1)
    assert row["mean_y"] == pytest.approx(20)
    assert row["median_y"] == pytest.approx(20)
    assert row["above_count"] == 1
    assert numpy_summary(clean)["std_y"] == pytest.approx(10)
    summary = build_summary(clean, quality, 1, 30)
    assert summary["correlation"]["overall"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }


def test_pearson_negative_and_constant():
    r = pearson_result(pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0]))
    assert r["status"] == "ok"
    assert r["r"] == pytest.approx(-1)
    const = pearson_result(pd.Series([2.0, 2.0, 2.0]), pd.Series([1.0, 2.0, 3.0]))
    assert const == {"pairs": 3, "r": None, "status": "constant_input"}


def test_pairs_use_one_mask():
    x = pd.Series([1.0, 2.0, 3.0, 4.0])
    y = pd.Series([2.0, np.nan, 6.0, 8.0])
    assert pearson_result(x, y)["pairs"] == 3


def build_pages():
    uniq = []
    for group, size in (("group-1", 9), ("group-2", 9), ("group-3", 8), ("group-4", 8)):
        for i in range(size):
            x = 5 if group == "group-4" else i + 2
            y = 10000 + 3000 * i + (500 if group == "group-2" else 0)
            if group in ("group-1", "group-2") and i == 3:
                y = "—"
            uniq.append(
                (f"V06-{len(uniq) + 1:03d}", group, str(x).replace(".", ","), y)
            )
    cards = [card(r, "2026-10-19", g, x, y) for r, g, x, y in uniq]
    first = cards[:20]
    second = cards[20:]
    second += [cards[0], cards[1]]  # 2 дублікати
    second += [
        card("BAD-1", "2026-13-01", "group-1", "3", "100"),
        card("BAD-2", "2026-10-19", "group-1", "-3", "100"),
        card("BAD-3", "2026-10-19", "group-1", "3", "abc"),
        card("BAD-4", "2026-10-19", "group-7", "3", "100"),
    ]
    return page(first), page(second)


def test_full_run(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, "VARIANT_NUMBER", 6)
    p1, p2 = build_pages()
    inp = tmp_path / "in"
    inp.mkdir()
    (inp / "page_1.html").write_text(p1, encoding="utf-8")
    (inp / "page_2.html").write_text(p2, encoding="utf-8")
    out = tmp_path / "out" / "run_01"

    assert main_module.main(["--input-dir", str(inp), "--output-dir", str(out)]) == 0
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 6
    assert summary["threshold"] == 20000
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["overall"]["pairs"] == 32
    assert summary["correlation"]["by_group"]["group-4"]["status"] == "constant_input"
    groups = pd.read_csv(out / "group_summary.csv")
    assert list(groups["rows"]) == [9, 9, 8, 8]
    assert list(groups["known_y"]) == [8, 8, 8, 8]
    assert (out / "rejected.csv").exists() and (out / "clean.csv").exists()

    assert main_module.main(["--input-dir", str(inp), "--output-dir", str(out)]) == 1


def test_missing_file_returns_error(tmp_path):
    (tmp_path / "in").mkdir()
    code = main_module.main(
        ["--input-dir", str(tmp_path / "in"), "--output-dir", str(tmp_path / "o")]
    )
    assert code == 1
    assert not (tmp_path / "o").exists()
