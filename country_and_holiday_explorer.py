import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path


CACHE_FILE = Path(__file__).parent / "country_queries.json"


class PublicInfoClient:
    COUNTRIES_API = "https://restcountries.com/v3.1"
    HOLIDAYS_API = "https://date.nager.at/api/v3/PublicHolidays"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def _get_json(self, url: str) -> object:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "DevLibrary-CountryExplorer/1.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                if not raw.strip():
                    return []
                return json.loads(raw)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                raise LookupError("Requested country or holiday data was not found (404).") from err
            raise RuntimeError(f"HTTP error {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Network error: {err.reason}") from err
        except json.JSONDecodeError as err:
            raise RuntimeError("Failed to decode JSON response.") from err

    def fetch_country_profile(self, country_name: str) -> dict:
        clean_name = country_name.strip()
        if not clean_name:
            raise ValueError("Country name cannot be empty.")

        encoded = urllib.parse.quote(clean_name)
        data = self._get_json(f"{self.COUNTRIES_API}/name/{encoded}")
        if not isinstance(data, list) or not data:
            raise LookupError(f"Country not found: {clean_name}")

        item = data[0]
        name_block = item.get("name") or {}
        currencies_block = item.get("currencies") or {}
        languages_block = item.get("languages") or {}

        currency_list = [
            f"{code} ({details.get('name', '')})"
            for code, details in currencies_block.items()
            if isinstance(details, dict)
        ]
        language_list = list(languages_block.values())

        return {
            "common_name": name_block.get("common", clean_name),
            "official_name": name_block.get("official", "-"),
            "cca2": item.get("cca2", ""),
            "region": item.get("region", "-"),
            "subregion": item.get("subregion", "-"),
            "capital": ", ".join(item.get("capital") or ["-"]),
            "population": int(item.get("population", 0)),
            "area_km2": float(item.get("area", 0.0)),
            "currencies": currency_list or ["-"],
            "languages": language_list or ["-"],
            "timezones": item.get("timezones") or ["-"],
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def fetch_public_holidays(self, country_code: str, year: int) -> dict:
        code = country_code.strip().upper()
        if len(code) != 2 or not code.isalpha():
            raise ValueError("Country code must be 2 letters (e.g., TR, DE, US, JP).")
        if not (2000 <= year <= 2100):
            raise ValueError("Year must be between 2000 and 2100.")

        data = self._get_json(f"{self.HOLIDAYS_API}/{year}/{code}")
        if not isinstance(data, list):
            raise RuntimeError("Unexpected holidays payload.")

        holidays: list[dict] = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            holidays.append({
                "date": entry.get("date", ""),
                "local_name": entry.get("localName", ""),
                "english_name": entry.get("name", ""),
                "global": bool(entry.get("global", True)),
            })

        return {
            "country_code": code,
            "year": year,
            "total": len(holidays),
            "holidays": holidays,
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class CountryExplorerApp:
    def __init__(self, cache_path: Path = CACHE_FILE):
        self.client = PublicInfoClient()
        self.cache_path = cache_path
        self.history: list[dict] = self._load_cache()

    def _load_cache(self) -> list[dict]:
        if not self.cache_path.exists():
            return []
        try:
            raw = self.cache_path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save_entry(self, kind: str, payload: dict) -> None:
        self.history.append({"kind": kind, "payload": payload})
        self.history = self.history[-100:]
        self.cache_path.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _print_country(self, info: dict) -> None:
        print("\n" + "=" * 60)
        print(f"  COUNTRY PROFILE: {info['common_name']} ({info['cca2']})")
        print("=" * 60)
        print(f"  Official Name : {info['official_name']}")
        print(f"  Capital       : {info['capital']}")
        print(f"  Region        : {info['region']} / {info['subregion']}")
        print(f"  Population    : {info['population']:,}")
        print(f"  Area          : {info['area_km2']:,.1f} km2")
        print(f"  Currencies    : {', '.join(info['currencies'])}")
        print(f"  Languages     : {', '.join(info['languages'])}")
        print(f"  Timezones     : {', '.join(info['timezones'][:3])}")
        print("=" * 60)

    def _print_holidays(self, bundle: dict) -> None:
        print("\n" + "=" * 72)
        print(f"  PUBLIC HOLIDAYS: {bundle['country_code']} - {bundle['year']} (Total: {bundle['total']})")
        print("=" * 72)
        if not bundle["holidays"]:
            print("  No public holidays returned.")
        else:
            print(f"  {'DATE':<12} {'LOCAL NAME':<28} {'ENGLISH NAME'}")
            print("  " + "-" * 68)
            for h in bundle["holidays"]:
                print(f"  {h['date']:<12} {h['local_name'][:27]:<28} {h['english_name'][:28]}")
        print("=" * 72)

    def run(self) -> None:
        while True:
            print("\n=== COUNTRY & HOLIDAY EXPLORER ===")
            print("[1] Search Country Profile")
            print("[2] List Public Holidays by Country Code & Year")
            print("[3] View Saved Queries Count")
            print("[4] Exit")

            choice = input("\nSelect an option: ").strip()

            if choice == "1":
                name = input("Country name in English (e.g., Turkey, Germany, Japan): ").strip()
                try:
                    info = self.client.fetch_country_profile(name)
                    self._print_country(info)
                    self._save_entry("country_profile", info)
                except (ValueError, LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "2":
                code = input("2-letter Country Code (e.g., TR, DE, US): ").strip()
                raw_year = input("Year (default 2026): ").strip()
                year = int(raw_year) if raw_year.isdigit() else 2026
                try:
                    bundle = self.client.fetch_public_holidays(code, year)
                    self._print_holidays(bundle)
                    self._save_entry("public_holidays", bundle)
                except (ValueError, LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "3":
                print(f"\nSaved queries in cache: {len(self.history)} ({self.cache_path.name})")

            elif choice == "4":
                print("Closing Country & Holiday Explorer.")
                break

            else:
                print("Invalid selection.")


if __name__ == "__main__":
    CountryExplorerApp().run()