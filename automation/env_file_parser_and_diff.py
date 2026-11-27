import json
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
PARSED_ENV_OUT = BASE_DIR / "parsed_env.json"


class DotEnvParser:
    @staticmethod
    def parse_file(env_path: Path) -> dict[str, str]:
        if not env_path.exists() or not env_path.is_file():
            raise FileNotFoundError(f".env file not found: {env_path}")

        parsed: dict[str, str] = {}
        lines = env_path.read_text(encoding="utf-8").splitlines()

        for raw_line in lines:
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith("export "):
                stripped = stripped[7:].strip()
            if "=" not in stripped:
                continue

            key, val = stripped.split("=", 1)
            clean_key = key.strip()
            if not clean_key:
                continue

            clean_val = val.strip()
            if len(clean_val) >= 2 and clean_val[0] == clean_val[-1] and clean_val[0] in ('"', "'"):
                clean_val = clean_val[1:-1]

            parsed[clean_key] = clean_val

        return parsed

    @staticmethod
    def compare_with_template(template_vars: dict[str, str], actual_vars: dict[str, str]) -> dict[str, Any]:
        missing_in_actual = sorted(set(template_vars.keys()) - set(actual_vars.keys()))
        extra_in_actual = sorted(set(actual_vars.keys()) - set(template_vars.keys()))
        empty_in_actual = sorted(k for k, v in actual_vars.items() if v == "")

        return {
            "template_count": len(template_vars),
            "actual_count": len(actual_vars),
            "missing_keys": missing_in_actual,
            "extra_keys": extra_in_actual,
            "empty_value_keys": empty_in_actual,
        }


def create_sample_env_pair(example_path: Path, actual_path: Path) -> None:
    example_path.write_text(
        "\n".join([
            "# Sample environment template",
            "APP_ENV=development",
            "API_PORT=8000",
            "API_KEY=",
            "DEBUG_MODE=true",
        ]),
        encoding="utf-8",
    )
    actual_path.write_text(
        "\n".join([
            'APP_ENV="production"',
            "API_PORT=8080",
            "API_KEY=",
            "CUSTOM_FEATURE_FLAG=1",
        ]),
        encoding="utf-8",
    )


def main() -> None:
    parser = DotEnvParser()
    sample_example = BASE_DIR / ".env.example"
    sample_actual = BASE_DIR / ".env.local"

    while True:
        print("\n=== DOTENV PARSER & DIFF TOOL ===")
        print("[1] Parse .env File & Export JSON")
        print("[2] Compare Template (.env.example) vs Target (.env)")
        print("[3] Generate Sample Files & Run Diff")
        print("[4] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            raw = input("Path to .env file: ").strip().strip('"')
            try:
                env_map = parser.parse_file(Path(raw))
                payload = {
                    "parsed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "source": str(Path(raw).resolve()),
                    "key_count": len(env_map),
                    "keys": sorted(env_map.keys()),
                }
                PARSED_ENV_OUT.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                print(f"Parsed {len(env_map)} key(s). Summary saved to {PARSED_ENV_OUT}")
            except (FileNotFoundError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "2":
            raw_tpl = input("Template file path (.env.example): ").strip().strip('"')
            raw_act = input("Target file path (.env): ").strip().strip('"')
            try:
                tpl = parser.parse_file(Path(raw_tpl))
                act = parser.parse_file(Path(raw_act))
                diff = parser.compare_with_template(tpl, act)
                print(f"\nMissing keys : {diff['missing_keys']}")
                print(f"Extra keys   : {diff['extra_keys']}")
                print(f"Empty values : {diff['empty_value_keys']}")
            except (FileNotFoundError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "3":
            create_sample_env_pair(sample_example, sample_actual)
            tpl = parser.parse_file(sample_example)
            act = parser.parse_file(sample_actual)
            diff = parser.compare_with_template(tpl, act)
            print(f"\nCreated {sample_example.name} and {sample_actual.name}")
            print(f"Missing keys : {diff['missing_keys']}")
            print(f"Extra keys   : {diff['extra_keys']}")
            print(f"Empty values : {diff['empty_value_keys']}")

        elif choice == "4":
            print("Exiting DotEnv Parser & Diff Tool.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()