import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
CLEAN_OUTPUT = BASE_DIR / "cleaned_records.json"


class RecordCleaner:
    MULTI_SPACE = re.compile(r"\s+")

    @classmethod
    def clean_text(cls, value: Any) -> str:
        if value is None:
            return ""
        text = str(value).strip()
        return cls.MULTI_SPACE.sub(" ", text)

    def normalize_records(self, raw_items: list[dict[str, Any]], key_field: str = "id") -> dict[str, Any]:
        seen_keys: set[str] = set()
        cleaned_list: list[dict[str, Any]] = []
        duplicates_removed = 0
        empty_dropped = 0

        for entry in raw_items:
            if not isinstance(entry, dict):
                empty_dropped += 1
                continue

            normalized: dict[str, Any] = {}
            for k, v in entry.items():
                clean_k = self.clean_text(k).lower().replace(" ", "_")
                if not clean_k:
                    continue
                if isinstance(v, (int, float, bool)):
                    normalized[clean_k] = v
                else:
                    normalized[clean_k] = self.clean_text(v)

            if not any(val != "" for val in normalized.values()):
                empty_dropped += 1
                continue

            dedup_key = str(normalized.get(key_field, "")).strip().lower()
            if not dedup_key:
                dedup_key = json.dumps(normalized, sort_keys=True, ensure_ascii=False)

            if dedup_key in seen_keys:
                duplicates_removed += 1
                continue

            seen_keys.add(dedup_key)
            cleaned_list.append(normalized)

        return {
            "cleaned_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "input_count": len(raw_items),
            "output_count": len(cleaned_list),
            "duplicates_removed": duplicates_removed,
            "empty_dropped": empty_dropped,
            "records": cleaned_list,
        }

    @staticmethod
    def filter_records(records: list[dict[str, Any]], field: str, query: str) -> list[dict[str, Any]]:
        target_field = field.strip().lower()
        needle = query.strip().lower()
        matches: list[dict[str, Any]] = []

        for rec in records:
            val = str(rec.get(target_field, "")).lower()
            if needle in val:
                matches.append(rec)
        return matches


def sample_messy_data() -> list[dict[str, Any]]:
    return [
        {"  ID ": " 101 ", " Title ": "  Smart   Folder   Organizer  ", " Tag ": " automation "},
        {"  ID ": " 101 ", " Title ": "Smart Folder Organizer", " Tag ": "automation"},
        {"  ID ": " 102 ", " Title ": " Budget   Ledger   CLI ", " Tag ": " finance "},
        {"  ID ": "", " Title ": "   ", " Tag ": "  "},
        {"  ID ": " 103 ", " Title ": " DNS &   IP   Lookup ", " Tag ": " api_tools "},
    ]


def main() -> None:
    cleaner = RecordCleaner()
    current_result: dict[str, Any] | None = None

    while True:
        print("\n=== STRUCTURED RECORD CLEANER ===")
        print("[1] Clean Sample Messy Records")
        print("[2] Clean JSON File (list of objects)")
        print("[3] Filter Cleaned Records by Field")
        print("[4] Save Cleaned Output to JSON")
        print("[5] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            current_result = cleaner.normalize_records(sample_messy_data(), key_field="id")
            print(
                f"\nInput: {current_result['input_count']} | "
                f"Kept: {current_result['output_count']} | "
                f"Duplicates removed: {current_result['duplicates_removed']} | "
                f"Empty dropped: {current_result['empty_dropped']}"
            )
            for r in current_result["records"]:
                print(" ", r)

        elif choice == "2":
            raw_path = input("JSON file path: ").strip().strip('"')
            key_field = input("Deduplicate by field (default id): ").strip().lower() or "id"
            src = Path(raw_path)
            try:
                if not src.exists():
                    raise FileNotFoundError(f"File not found: {src}")
                loaded = json.loads(src.read_text(encoding="utf-8"))
                items = loaded["rows"] if isinstance(loaded, dict) and isinstance(loaded.get("rows"), list) else loaded
                if not isinstance(items, list):
                    raise ValueError("JSON root must be a list or contain a 'rows' list.")
                current_result = cleaner.normalize_records(items, key_field=key_field)
                print(f"Cleaned {current_result['output_count']} unique records.")
            except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "3":
            if not current_result or not current_result.get("records"):
                print("No cleaned records in memory yet. Run option 1 or 2 first.")
                continue
            field = input("Field name (e.g., tag, title): ").strip()
            needle = input("Search text: ").strip()
            hits = cleaner.filter_records(current_result["records"], field, needle)
            print(f"\nFound {len(hits)} matching record(s):")
            for h in hits:
                print(" ", h)

        elif choice == "4":
            if not current_result:
                print("Nothing to save yet.")
                continue
            CLEAN_OUTPUT.write_text(
                json.dumps(current_result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"Saved cleaned output to: {CLEAN_OUTPUT}")

        elif choice == "5":
            print("Exiting Structured Record Cleaner.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()