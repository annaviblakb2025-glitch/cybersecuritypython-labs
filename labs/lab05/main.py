import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05.analysis import (
    CalculationError,
    NoCleanRowsError,
    build_summary,
    clean_data,
    group_summary,
)
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page
from shared.student import VARIANT_NUMBER

VARIANT_SETTINGS = {6: {"threshold": 20000}}
PAGES = ("page_1.html", "page_2.html")
OUTPUT_FILES = ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Лабораторна 5: Прикладні бібліотеки Python "
        "для аналізу даних та парсингу"
    )
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser.parse_args(argv)


def load_raw(input_dir: Path) -> pd.DataFrame:
    records = []
    for name in PAGES:
        html = (input_dir / name).read_text(encoding="utf-8")
        records.extend(parse_page(html, name))
    return pd.DataFrame(records, columns=RAW_COLUMNS)


def render_outputs(clean, rejected, groups, summary) -> dict[str, str]:
    return {
        "clean.csv": clean.to_csv(index=False, date_format="%Y-%m-%d"),
        "rejected.csv": rejected.to_csv(index=False),
        "group_summary.csv": groups.to_csv(index=False),
        "summary.json": json.dumps(
            summary, ensure_ascii=False, indent=2, allow_nan=False
        )
        + "\n",
    }


def run(input_dir: Path, output_dir: Path) -> int:
    settings = VARIANT_SETTINGS.get(VARIANT_NUMBER)
    if settings is None:
        print(f"Помилка: немає налаштувань для варіанта {VARIANT_NUMBER}.")
        return 1
    threshold = settings["threshold"]

    try:
        raw = load_raw(input_dir)
        clean, rejected, quality = clean_data(raw)
        if clean.empty:
            raise NoCleanRowsError
        groups = group_summary(clean, threshold)
        summary = build_summary(clean, quality, VARIANT_NUMBER, threshold)
        texts = render_outputs(clean, rejected, groups, summary)
    except FileNotFoundError as error:
        print(f"Помилка: не знайдено файл {error.filename}.")
        return 1
    except UnicodeDecodeError:
        print("Помилка: вхідний файл не є коректним UTF-8.")
        return 1
    except PageStructureError as error:
        print(f"Помилка структури сторінки: {error}")
        return 1
    except NoCleanRowsError:
        print("Помилка: після очищення не лишилось придатних рядків.")
        return 1
    except (CalculationError, ValueError) as error:
        print(f"Помилка обчислення: {error}")
        return 1
    except OSError as error:
        print(f"Помилка читання {input_dir}: {error.strerror}.")
        return 1

    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        print(f"Каталог {output_dir} не порожній. Оберіть новий каталог результатів.")
        return 1
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        for name in OUTPUT_FILES:
            (output_dir / name).write_text(texts[name], encoding="utf-8")
    except OSError as error:
        print(f"Помилка запису в {output_dir}: {error.strerror}. Результат неповний.")
        return 1

    top = groups["above_count"].max()
    top_groups = ", ".join(groups.loc[groups["above_count"] == top, "group"])
    print(f"Готово: чотири файли записано в {output_dir}.")
    if top > 0:
        print(f"Найбільше записів з y >= {threshold}: {top_groups} ({top}).")
    else:
        print(f"Жоден запис не досяг порога y >= {threshold}.")
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    return run(args.input_dir, args.output_dir)


if __name__ == "__main__":
    sys.exit(main())
