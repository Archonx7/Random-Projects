import json
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
AUDIT_LOG_FILE = BASE_DIR / "config_audit_log.json"

TYPE_MAP: dict[str, type | tuple[type, ...]] = {
    "str": str,
    "int": int,
    "float": (int, float),
    "bool": bool,
    "list": list,
    "dict": dict,
}

DEFAULT_SCHEMA: dict[str, str] = {
    "app_name": "str",
    "port": "int",
    "timeout_sec": "float",
    "debug": "bool",
    "allowed_hosts": "list",
    "paths": "dict",
}


class JsonConfigValidator:
    def __init__(self, audit_path: Path = AUDIT_LOG_FILE):
        self.audit_path = audit_path

    @staticmethod
    def _matches_type(value: Any, expected_name: str) -> bool:
        expected = TYPE_MAP.get(expected_name)
        if expected is None:
            return True
        # Python'da bool, int'in alt sınıfıdır; tip kontrolünde ayırmak gerekir
        if expected_name == "int":
            return isinstance(value, int) and not isinstance(value, bool)
        if expected_name == "float":
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        return isinstance(value, expected)

    def validate(self, config_path: Path, schema: dict[str, str]) -> dict[str, Any]:
        if not config_path.exists() or not config_path.is_file():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        raw_content = config_path.read_text(encoding="utf-8")
        data = json.loads(raw_content)
        if not isinstance(data, dict):
            raise ValueError("Root JSON element must be an object ({...}).")

        missing_keys: list[str] = []
        type_mismatches: list[dict[str, str]] = []

        for key, expected_type in schema.items():
            if key not in data:
                missing_keys.append(key)
                continue
            actual_val = data[key]
            if not self._matches_type(actual_val, expected_type):
                type_mismatches.append({
                    "key": key,
                    "expected": expected_type,
                    "actual": type(actual_val).__name__,
                })

        extra_keys = sorted(set(data.keys()) - set(schema.keys()))
        is_valid = len(missing_keys) == 0 and len(type_mismatches) == 0

        return {
            "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "config_file": str(config_path.resolve()),
            "valid": is_valid,
            "missing_keys": missing_keys,
            "type_mismatches": type_mismatches,
            "extra_keys": extra_keys,
        }

    def record_audit(self, result: dict[str, Any]) -> Path:
        history: list[dict[str, Any]] = []
        if self.audit_path.exists():
            try:
                loaded = json.loads(self.audit_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    history = loaded
            except (json.JSONDecodeError, OSError):
                history = []

        history.append(result)
        history = history[-100:]
        self.audit_path.write_text(
            json.dumps(history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.audit_path


def create_sample_config(target_path: Path) -> None:
    sample = {
        "app_name": "LocalServiceRunner",
        "port": 8080,
        "timeout_sec": 5.0,
        "debug": False,
        "allowed_hosts": ["127.0.0.1", "localhost"],
        "paths": {"logs": "./logs", "data": "./data"},
    }
    target_path.write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")


def print_result(res: dict[str, Any]) -> None:
    status_label = "PASSED" if res["valid"] else "FAILED"
    print("\n" + "=" * 62)
    print(f"  CONFIG VALIDATION: {status_label}")
    print("=" * 62)
    print(f"  File        : {res['config_file']}")
    print(f"  Checked At  : {res['checked_at']}")
    print(f"  Missing Keys: {res['missing_keys'] if res['missing_keys'] else 'None'}")

    if res["type_mismatches"]:
        print("  Type Errors :")
        for err in res["type_mismatches"]:
            print(f"    - {err['key']}: expected {err['expected']}, got {err['actual']}")
    else:
        print("  Type Errors : None")

    if res["extra_keys"]:
        print(f"  Extra Keys  : {', '.join(res['extra_keys'])}")
    print("=" * 62)


def main() -> None:
    validator = JsonConfigValidator()
    sample_file = BASE_DIR / "sample_config.json"

    while True:
        print("\n=== JSON CONFIG VALIDATOR ===")
        print("[1] Validate JSON Config File")
        print("[2] Generate Sample Config & Validate")
        print("[3] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            raw_path = input(f"JSON config path (Enter for {sample_file.name}): ").strip().strip('"')
            target = Path(raw_path) if raw_path else sample_file
            try:
                res = validator.validate(target, DEFAULT_SCHEMA)
                print_result(res)
                validator.record_audit(res)
            except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "2":
            create_sample_config(sample_file)
            res = validator.validate(sample_file, DEFAULT_SCHEMA)
            print_result(res)
            saved = validator.record_audit(res)
            print(f"Sample created at {sample_file} | Audit logged to {saved}")

        elif choice == "3":
            print("Exiting JSON Config Validator.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()