import csv
import json
import statistics
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent


class DataTransformer:
    def __init__(self, base_dir: Path = BASE_DIR):
        self.base_dir = base_dir

    @staticmethod
    def _coerce_value(raw: str) -> Any:
        text = raw.strip()
        if text == "":
            return ""
        lowered = text.lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
        try:
            if "." not in text and "e" not in lowered:
                return int(text)
            return float(text)
        except ValueError:
            return text

    def csv_to_json(self, csv_path: Path, json_path: Path, infer_types: bool = True) -> int:
        if not csv_path.exists() or not csv_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError("CSV file has no header row.")

            records: list[dict[str, Any]] = []
            for row in reader:
                cleaned_row: dict[str, Any] = {}
                for key, val in row.items():
                    if key is None:
                        continue
                    clean_key = key.strip()
                    val_str = val if val is not None else ""
                    cleaned_row[clean_key] = self._coerce_value(val_str) if infer_types else val_str.strip()
                records.append(cleaned_row)

        payload = {
            "source_csv": str(csv_path),
            "converted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "row_count": len(records),
            "rows": records,
        }
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return len(records)

    def json_to_csv(self, json_path: Path, csv_path: Path) -> int:
        if not json_path.exists() or not json_path.is_file():
            raise FileNotFoundError(f"JSON file not found: {json_path}")

        data = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("rows"), list):
            rows = data["rows"]
        elif isinstance(data, list):
            rows = data
        else:
            raise ValueError("JSON must be a list of objects or a dict containing a 'rows' list.")

        if not rows:
            csv_path.write_text("", encoding="utf-8")
            return 0

        fieldnames: list[str] = []
        for item in rows:
            if isinstance(item, dict):
                for key in item.keys():
                    if key not in fieldnames:
                        fieldnames.append(key)

        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for item in rows:
                if isinstance(item, dict):
                    writer.writerow({k: item.get(k, "") for k in fieldnames})

        return len(rows)

    def numeric_summary(self, csv_path: Path) -> dict[str, dict[str, float | int]]:
        if not csv_path.exists() or not csv_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        columns: dict[str, list[float]] = {}
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError("CSV file has no headers.")

            for col in reader.fieldnames:
                if col:
                    columns[col.strip()] = []

            for row in reader:
                for col, bucket in columns.items():
                    raw_val = (row.get(col) or "").strip().replace(",", ".")
                    if not raw_val:
                        continue
                    try:
                        bucket.append(float(raw_val))
                    except ValueError:
                        continue

        summary: dict[str, dict[str, float | int]] = {}
        for col, values in columns.items():
            if len(values) >= 1:
                summary[col] = {
                    "count": len(values),
                    "min": round(min(values), 4),
                    "max": round(max(values), 4),
                    "mean": round(statistics.mean(values), 4),
                    "median": round(statistics.median(values), 4),
                }
        return summary


def create_sample_csv(path: Path) -> None:
    lines = [
        "id,module,latency_ms,status_code,active",
        "1,auth_service,42.5,200,true",
        "2,billing_api,118.0,200,true",
        "3,search_worker,310.4,502,false",
        "4,auth_service,38.2,200,true",
        "5,report_job,540.0,200,true",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def print_summary(summary: dict[str, dict[str, float | int]]) -> None:
    if not summary:
        print("\nNo numeric columns found.")
        return
    print("\n" + "=" * 68)
    print(f"{'COLUMN':<18} {'COUNT':>6} {'MIN':>10} {'MAX':>10} {'MEAN':>10} {'MEDIAN':>10}")
    print("=" * 68)
    for col, stats in summary.items():
        print(
            f"{col[:17]:<18} {stats['count']:>6} {stats['min']:>10} "
            f"{stats['max']:>10} {stats['mean']:>10} {stats['median']:>10}"
        )
    print("=" * 68)


def main() -> None:
    transformer = DataTransformer()
    sample_csv = BASE_DIR / "sample_metrics.csv"
    default_json = BASE_DIR / "metrics_output.json"
    roundtrip_csv = BASE_DIR / "metrics_roundtrip.csv"

    while True:
        print("\n=== CSV <-> JSON TRANSFORMER ===")
        print("[1] Convert CSV to JSON")
        print("[2] Convert JSON to CSV")
        print("[3] Numeric Column Summary (CSV)")
        print("[4] Generate Sample CSV & Run Full Demo")
        print("[5] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            raw_src = input(f"CSV path (Enter for {sample_csv.name}): ").strip().strip('"')
            src = Path(raw_src) if raw_src else sample_csv
            raw_dst = input(f"Output JSON path (Enter for {default_json.name}): ").strip().strip('"')
            dst = Path(raw_dst) if raw_dst else default_json
            try:
                count = transformer.csv_to_json(src, dst)
                print(f"Converted {count} rows -> {dst}")
            except (FileNotFoundError, ValueError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "2":
            raw_src = input(f"JSON path (Enter for {default_json.name}): ").strip().strip('"')
            src = Path(raw_src) if raw_src else default_json
            raw_dst = input(f"Output CSV path (Enter for {roundtrip_csv.name}): ").strip().strip('"')
            dst = Path(raw_dst) if raw_dst else roundtrip_csv
            try:
                count = transformer.json_to_csv(src, dst)
                print(f"Exported {count} rows -> {dst}")
            except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "3":
            raw_src = input(f"CSV path (Enter for {sample_csv.name}): ").strip().strip('"')
            src = Path(raw_src) if raw_src else sample_csv
            try:
                summary = transformer.numeric_summary(src)
                print_summary(summary)
            except (FileNotFoundError, ValueError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "4":
            create_sample_csv(sample_csv)
            rows_json = transformer.csv_to_json(sample_csv, default_json)
            rows_csv = transformer.json_to_csv(default_json, roundtrip_csv)
            summary = transformer.numeric_summary(sample_csv)
            print(f"\nCreated {sample_csv.name} | JSON rows: {rows_json} | CSV roundtrip rows: {rows_csv}")
            print_summary(summary)

        elif choice == "5":
            print("Exiting CSV <-> JSON Transformer.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()