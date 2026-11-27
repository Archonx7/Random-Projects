import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


HISTORY_FILE = Path(__file__).parent / "health_history.json"
DEFAULT_TARGETS = [
    "https://api.open-meteo.com/v1/forecast?latitude=39.7767&longitude=30.5206&current=temperature_2m",
    "https://api.frankfurter.app/latest?from=USD&to=TRY",
    "https://api.github.com",
]


class EndpointProbe:
    def __init__(self, timeout: int = 8):
        self.timeout = timeout

    def check_url(self, url: str) -> dict:
        clean_url = url.strip()
        if not (clean_url.startswith("http://") or clean_url.startswith("https://")):
            raise ValueError(f"URL must start with http:// or https:// -> {clean_url}")

        req = urllib.request.Request(
            clean_url,
            headers={"User-Agent": "DevLibrary-HealthMonitor/1.0"},
        )
        start = time.perf_counter()
        status_code: Optional_int | None = None
        ok = False
        error_msg = ""
        byte_size = 0

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status_code = getattr(resp, "status", resp.getcode())
                body = resp.read()
                byte_size = len(body)
                ok = 200 <= int(status_code) < 400
        except urllib.error.HTTPError as err:
            status_code = err.code
            error_msg = f"HTTP {err.code}: {err.reason}"
        except urllib.error.URLError as err:
            error_msg = f"URL Error: {err.reason}"
        except TimeoutError:
            error_msg = "Request timed out"

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "url": clean_url,
            "ok": ok,
            "status_code": status_code,
            "latency_ms": elapsed_ms,
            "bytes": byte_size,
            "error": error_msg,
            "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class HealthMonitorApp:
    def __init__(self, history_path: Path = HISTORY_FILE):
        self.probe = EndpointProbe()
        self.history_path = history_path
        self.targets: list[str] = list(DEFAULT_TARGETS)
        self.history: list[dict] = self._load_history()

    def _load_history(self) -> list[dict]:
        if not self.history_path.exists():
            return []
        try:
            raw = self.history_path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save_history(self) -> None:
        self.history_path.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def run_check_cycle(self) -> None:
        if not self.targets:
            print("\nNo target URLs configured.")
            return

        print("\n" + "-" * 78)
        print(f"{'STATUS':<8} {'CODE':<6} {'LATENCY':>10} {'SIZE(B)':>9}  URL")
        print("-" * 78)

        cycle_results: list[dict] = []
        for url in self.targets:
            res = self.probe.check_url(url)
            cycle_results.append(res)
            state = "UP" if res["ok"] else "DOWN"
            code_str = str(res["status_code"]) if res["status_code"] is not None else "-"
            lat_str = f"{res['latency_ms']} ms"
            print(f"{state:<8} {code_str:<6} {lat_str:>10} {res['bytes']:>9}  {res['url'][:42]}")
            if res["error"]:
                print(f"         -> {res['error']}")

        print("-" * 78)
        self.history.extend(cycle_results)
        self.history = self.history[-200:]
        self._save_history()

    def run(self) -> None:
        while True:
            print("\n=== ENDPOINT HEALTH MONITOR ===")
            print("[1] Run Health Check Now")
            print("[2] Add Target URL")
            print("[3] List Configured URLs")
            print("[4] View Total History Checks")
            print("[5] Exit")

            choice = input("\nSelect an option: ").strip()

            if choice == "1":
                self.run_check_cycle()

            elif choice == "2":
                new_url = input("Enter full URL (https://...): ").strip()
                try:
                    self.probe.check_url(new_url)
                    self.targets.append(new_url)
                    print("Added URL to target list.")
                except ValueError as err:
                    print(f"Invalid URL: {err}")

            elif choice == "3":
                print("\nConfigured Targets:")
                for idx, u in enumerate(self.targets, start=1):
                    print(f"  {idx}. {u}")

            elif choice == "4":
                print(f"\nTotal recorded checks: {len(self.history)} ({self.history_path.name})")

            elif choice == "5":
                print("Exiting Endpoint Health Monitor.")
                break

            else:
                print("Invalid selection.")


if __name__ == "__main__":
    HealthMonitorApp().run()