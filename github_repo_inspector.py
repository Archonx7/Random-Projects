import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional


REPORT_FILE = Path(__file__).parent / "github_report.json"


class GitHubClient:
    BASE_URL = "https://api.github.com"

    def __init__(self, timeout: int = 10):
        self.timeout = timeout

    def _get(self, endpoint: str, params: Optional[dict] = None) -> object:
        url = f"{self.BASE_URL}{endpoint}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "DevLibrary-GitHubInspector/1.0",
                "Accept": "application/vnd.github+json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                raise LookupError("GitHub user or resource not found (404).") from err
            if err.code == 403:
                raise RuntimeError("GitHub API rate limit reached (403). Try again shortly.") from err
            raise RuntimeError(f"HTTP error {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Network error: {err.reason}") from err
        except json.JSONDecodeError as err:
            raise RuntimeError("Invalid JSON received from GitHub API.") from err

    def get_user_profile(self, username: str) -> dict:
        clean_user = username.strip()
        if not clean_user:
            raise ValueError("Username cannot be empty.")
        data = self._get(f"/users/{urllib.parse.quote(clean_user)}")
        if not isinstance(data, dict):
            raise RuntimeError("Unexpected profile payload.")
        return {
            "login": data.get("login"),
            "name": data.get("name") or "-",
            "bio": (data.get("bio") or "-").strip(),
            "public_repos": data.get("public_repos", 0),
            "followers": data.get("followers", 0),
            "following": data.get("following", 0),
            "profile_url": data.get("html_url"),
            "created_at": data.get("created_at"),
        }

    def get_user_repos(self, username: str, sort_by: str = "stars", limit: int = 15) -> list[dict]:
        clean_user = username.strip()
        if not clean_user:
            raise ValueError("Username cannot be empty.")

        raw_repos = self._get(
            f"/users/{urllib.parse.quote(clean_user)}/repos",
            params={"per_page": 100, "type": "owner"},
        )
        if not isinstance(raw_repos, list):
            raise RuntimeError("Unexpected repositories payload.")

        cleaned: list[dict] = []
        for item in raw_repos:
            if not isinstance(item, dict):
                continue
            cleaned.append({
                "name": item.get("name", ""),
                "language": item.get("language") or "Other",
                "stars": int(item.get("stargazers_count", 0)),
                "forks": int(item.get("forks_count", 0)),
                "open_issues": int(item.get("open_issues_count", 0)),
                "updated_at": item.get("updated_at", ""),
                "url": item.get("html_url", ""),
            })

        if sort_by == "stars":
            cleaned.sort(key=lambda r: r["stars"], reverse=True)
        elif sort_by == "updated":
            cleaned.sort(key=lambda r: r["updated_at"], reverse=True)
        elif sort_by == "name":
            cleaned.sort(key=lambda r: r["name"].lower())

        return cleaned[:max(1, limit)]


class GitHubInspectorApp:
    def __init__(self, report_path: Path = REPORT_FILE):
        self.client = GitHubClient()
        self.report_path = report_path
        self.last_report: Optional[dict] = None

    def print_profile(self, profile: dict) -> None:
        print("\n" + "=" * 54)
        print(f"  GITHUB PROFILE: @{profile['login']}")
        print("=" * 54)
        print(f"  Name         : {profile['name']}")
        print(f"  Bio          : {profile['bio']}")
        print(f"  Public Repos : {profile['public_repos']}")
        print(f"  Followers    : {profile['followers']} | Following: {profile['following']}")
        print(f"  URL          : {profile['profile_url']}")
        print("=" * 54)

    def print_repos(self, repos: list[dict]) -> None:
        if not repos:
            print("\nNo public repositories found.")
            return
        print("\n" + "-" * 76)
        print(f"{'REPOSITORY':<26} {'LANGUAGE':<14} {'STARS':>7} {'FORKS':>7} {'ISSUES':>7}")
        print("-" * 76)
        for r in repos:
            print(
                f"{r['name'][:25]:<26} {r['language'][:13]:<14} "
                f"{r['stars']:>7} {r['forks']:>7} {r['open_issues']:>7}"
            )
        print("-" * 76)

    def save_report(self) -> Path:
        if not self.last_report:
            raise ValueError("No inspection data available to save.")
        self.report_path.write_text(
            json.dumps(self.last_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.report_path

    def run(self) -> None:
        while True:
            print("\n=== GITHUB REPO INSPECTOR ===")
            print("[1] Inspect User & Top Repos (by Stars)")
            print("[2] Inspect User Repos (by Last Updated)")
            print("[3] Save Last Inspection to JSON")
            print("[4] Exit")

            choice = input("\nSelect an option: ").strip()

            if choice in ("1", "2"):
                username = input("GitHub username: ").strip()
                sort_mode = "stars" if choice == "1" else "updated"
                raw_limit = input("How many repos to show (default 10): ").strip()
                limit = int(raw_limit) if raw_limit.isdigit() else 10

                try:
                    profile = self.client.get_user_profile(username)
                    repos = self.client.get_user_repos(username, sort_by=sort_mode, limit=limit)
                    self.print_profile(profile)
                    self.print_repos(repos)
                    self.last_report = {
                        "inspected_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "sort_mode": sort_mode,
                        "profile": profile,
                        "repositories": repos,
                    }
                except (ValueError, LookupError, RuntimeError) as err:
                    print(f"Error: {err}")

            elif choice == "3":
                try:
                    saved_path = self.save_report()
                    print(f"Report saved to: {saved_path}")
                except (ValueError, OSError) as err:
                    print(f"Cannot save: {err}")

            elif choice == "4":
                print("Closing GitHub Repo Inspector.")
                break

            else:
                print("Invalid selection.")


if __name__ == "__main__":
    GitHubInspectorApp().run()