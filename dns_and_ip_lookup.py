import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path


HISTORY_FILE = Path(__file__).parent / "lookup_history.json"
DNS_RECORD_TYPES = ["A", "AAAA", "MX", "TXT", "NS"]


class NetworkLookupClient:
    DNS_API_URL = "https://dns.google/resolve"
    IP_API_URL = "https://ipwho.is/"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def _get_json(self, url: str) -> dict:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "DevLibrary-NetLookup/1.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    raise ValueError("Unexpected JSON response format.")
                return parsed
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"HTTP error {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Network error: {err.reason}") from err
        except json.JSONDecodeError as err:
            raise RuntimeError("Failed to decode JSON response.") from err

    def query_dns_records(self, domain: str, record_type: str = "A") -> dict:
        clean_domain = domain.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        clean_type = record_type.strip().upper()

        if not clean_domain or "." not in clean_domain:
            raise ValueError("Please enter a valid domain name (e.g., example.com).")
        if clean_type not in DNS_RECORD_TYPES:
            raise ValueError(f"Unsupported DNS record type. Choose from: {', '.join(DNS_RECORD_TYPES)}")

        query = urllib.parse.urlencode({"name": clean_domain, "type": clean_type})
        data = self._get_json(f"{self.DNS_API_URL}?{query}")

        answers: list[dict] = []
        for item in data.get("Answer") or []:
            if isinstance(item, dict):
                answers.append({
                    "name": item.get("name", clean_domain),
                    "type": clean_type,
                    "ttl": item.get("TTL", 0),
                    "data": item.get("data", ""),
                })

        return {
            "domain": clean_domain,
            "record_type": clean_type,
            "status_code": data.get("Status", -1),
            "answers": answers,
            "queried_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def query_ip_info(self, target_ip: str = "") -> dict:
        clean_ip = target_ip.strip()
        endpoint = f"{self.IP_API_URL}{urllib.parse.quote(clean_ip)}" if clean_ip else self.IP_API_URL
        data = self._get_json(endpoint)

        if data.get("success") is False:
            raise LookupError(data.get("message") or "IP lookup failed.")

        connection = data.get("connection") or {}
        timezone_info = data.get("timezone") or {}

        return {
            "ip": data.get("ip", "-"),
            "type": data.get("type", "-"),
            "country": data.get("country", "-"),
            "region": data.get("region", "-"),
            "city": data.get("city", "-"),
            "isp": connection.get("isp") or connection.get("org") or "-",
            "asn": connection.get("asn", "-"),
            "timezone": timezone_info.get("id", "-"),
            "queried_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class NetworkLookupApp:
    def __init__(self, history_path: Path = HISTORY_FILE):
        self.client = NetworkLookupClient()
        self.history_path = history_path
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

    def _save_entry(self, kind: str, payload: dict) -> None:
        self.history.append({"kind": kind, "payload": payload})
        self.history = self.history[-150:]
        self.history_path.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _print_dns_result(self, res: dict) -> None:
        print("\n" + "=" * 66)
        print(f"  DNS LOOKUP: {res['domain']} ({res['record_type']})")
        print("=" * 66)
        if not res["answers"]:
            print("  No records returned for this query.")
        else:
            print(f"  {'TYPE':<6} {'TTL':>7}  ANSWER")
            print("  " + "-" * 62)
            for ans in res["answers"]:
                print(f"  {ans['type']:<6} {str(ans['ttl']):>7}  {ans['data']}")
        print("=" * 66)

    def _print_ip_result(self, info: dict) -> None:
        print("\n" + "=" * 54)
        print(f"  IP & GEO LOOKUP: {info['ip']}")
        print("=" * 54)
        print(f"  Type      : {info['type']}")
        print(f"  Location  : {info['city']} / {info['region']} / {info['country']}")
        print(f"  ISP       : {info['isp']} (ASN: {info['asn']})")
        print(f"  Timezone  : {info['timezone']}")
        print(f"  Queried At: {info['queried_at']}")
        print("=" * 54)

    def run(self) -> None:
        while True:
            print("\n=== DNS & IP LOOKUP TOOL ===")
            print("[1] Query DNS Records (A, AAAA, MX, TXT, NS)")
            print("[2] Inspect IP Address (Leave blank for current IP)")
            print("[3] View Saved Lookup Count")
            print("[4] Exit")

            choice = input("\nSelect an option: ").strip()

            if choice == "1":
                domain = input("Domain name (e.g., github.com): ").strip()
                rec_type = input("Record type [A/AAAA/MX/TXT/NS] (default A): ").strip() or "A"
                try:
                    res = self.client.query_dns_records(domain, rec_type)
                    self._print_dns_result(res)
                    self._save_entry("dns", res)
                except (ValueError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "2":
                ip_input = input("Target IP (press Enter for your public IP): ").strip()
                try:
                    info = self.client.query_ip_info(ip_input)
                    self._print_ip_result(info)
                    self._save_entry("ip", info)
                except (LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "3":
                print(f"\nTotal saved lookups: {len(self.history)} ({self.history_path.name})")

            elif choice == "4":
                print("Closing DNS & IP Lookup Tool.")
                break

            else:
                print("Invalid selection.")


if __name__ == "__main__":
    NetworkLookupApp().run()