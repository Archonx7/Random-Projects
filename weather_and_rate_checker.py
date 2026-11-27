import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional


CACHE_FILE = Path(__file__).parent / "api_cache.json"


class HttpJsonClient:
    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def get_json(self, url: str) -> dict:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "DevLibraryClient/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw_data = response.read().decode("utf-8")
                parsed = json.loads(raw_data)
                if not isinstance(parsed, dict):
                    raise ValueError("Unexpected JSON root structure.")
                return parsed
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"HTTP error {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Network error: {err.reason}") from err
        except json.JSONDecodeError as err:
            raise RuntimeError("Failed to decode JSON response.") from err


class WeatherService:
    GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
    FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, client: HttpJsonClient):
        self.client = client

    def get_current_weather(self, city_name: str) -> dict:
        clean_city = city_name.strip()
        if not clean_city:
            raise ValueError("City name cannot be empty.")

        geo_query = urllib.parse.urlencode({"name": clean_city, "count": 1, "language": "tr"})
        geo_data = self.client.get_json(f"{self.GEOCODE_URL}?{geo_query}")
        results = geo_data.get("results") or []
        if not results:
            raise LookupError(f"City not found: {clean_city}")

        place = results[0]
        lat = place["latitude"]
        lon = place["longitude"]
        resolved_name = place.get("name", clean_city)
        country = place.get("country", "")

        weather_query = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            }
        )
        weather_data = self.client.get_json(f"{self.FORECAST_URL}?{weather_query}")
        current = weather_data.get("current") or {}

        return {
            "city": resolved_name,
            "country": country,
            "temperature_c": current.get("temperature_2m"),
            "humidity_pct": current.get("relative_humidity_2m"),
            "wind_kmh": current.get("wind_speed_10m"),
            "weather_code": current.get("weather_code"),
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class ExchangeRateService:
    BASE_URL = "https://api.frankfurter.app/latest"

    def __init__(self, client: HttpJsonClient):
        self.client = client

    def get_rate(self, base_currency: str, target_currency: str, amount: float = 1.0) -> dict:
        base = base_currency.strip().upper()
        target = target_currency.strip().upper()

        if len(base) != 3 or len(target) != 3:
            raise ValueError("Currency codes must be 3 letters (e.g., USD, EUR, TRY).")
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")

        query = urllib.parse.urlencode({"from": base, "to": target, "amount": amount})
        data = self.client.get_json(f"{self.BASE_URL}?{query}")
        rates = data.get("rates") or {}
        if target not in rates:
            raise LookupError(f"Rate not available for {base} -> {target}.")

        converted_amount = float(rates[target])
        unit_rate = round(converted_amount / amount, 6)

        return {
            "from": base,
            "to": target,
            "amount": amount,
            "converted": round(converted_amount, 4),
            "unit_rate": unit_rate,
            "date": data.get("date", ""),
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class ApiToolApp:
    def __init__(self, cache_path: Path = CACHE_FILE):
        self.client = HttpJsonClient()
        self.weather_service = WeatherService(self.client)
        self.rate_service = ExchangeRateService(self.client)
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

    def _save_result(self, category: str, payload: dict) -> None:
        self.history.append({"category": category, "payload": payload})
        self.cache_path.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def run(self) -> None:
        while True:
            print("\n=== API TOOLS CLI ===")
            print("[1] Check Current Weather")
            print("[2] Convert Currency Rate")
            print("[3] View Saved History Count")
            print("[4] Exit")

            choice = input("\nSelect an option: ").strip()

            if choice == "1":
                city = input("City name (e.g., Eskisehir, Ankara): ").strip()
                try:
                    info = self.weather_service.get_current_weather(city)
                    print(f"\nCity        : {info['city']} ({info['country']})")
                    print(f"Temperature : {info['temperature_c']} C")
                    print(f"Humidity    : {info['humidity_pct']}%")
                    print(f"Wind Speed  : {info['wind_kmh']} km/h")
                    print(f"Updated     : {info['fetched_at']}")
                    self._save_result("weather", info)
                except (ValueError, LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "2":
                base = input("From currency (e.g., USD, EUR): ").strip()
                target = input("To currency (e.g., TRY, USD): ").strip()
                raw_amt = input("Amount (default 1): ").strip().replace(",", ".")
                amount = float(raw_amt) if raw_amt else 1.0
                try:
                    info = self.rate_service.get_rate(base, target, amount)
                    print(
                        f"\n{info['amount']} {info['from']} = "
                        f"{info['converted']} {info['to']} (1 {info['from']} = {info['unit_rate']} {info['to']})"
                    )
                    print(f"Rate Date   : {info['date']}")
                    self._save_result("exchange_rate", info)
                except ValueError:
                    print("Invalid amount.")
                except (LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "3":
                print(f"\nSaved records in cache: {len(self.history)} ({self.cache_path.name})")

            elif choice == "4":
                print("Closing API Tools CLI.")
                break

            else:
                print("Invalid selection.")


if __name__ == "__main__":
    app = ApiToolApp()
    app.run()