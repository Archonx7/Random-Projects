import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional


DEFAULT_REPORT = Path(__file__).parent / "analysis_report.json"


class LogAndTextAnalyzer:
    LEVEL_PATTERN = re.compile(r"\b(ERROR|WARN|WARNING|INFO|DEBUG|CRITICAL)\b", re.IGNORECASE)
    EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
    IPV4_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    WORD_PATTERN = re.compile(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9_]{3,}")

    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.lines: list[str] = []
        self.report: dict = {}

    def load_lines(self) -> None:
        if not self.file_path.exists() or not self.file_path.is_file():
            raise FileNotFoundError(f"File not found: {self.file_path}")
        content = self.file_path.read_text(encoding="utf-8", errors="replace")
        self.lines = content.splitlines()

    def analyze(self, top_n: int = 10) -> dict:
        self.load_lines()

        level_counts: Counter[str] = Counter()
        word_counts: Counter[str] = Counter()
        email_counts: Counter[str] = Counter()
        ip_counts: Counter[str] = Counter()
        error_samples: list[dict] = []

        non_empty_lines = 0
        total_chars = 0

        for line_no, line in enumerate(self.lines, start=1):
            total_chars += len(line)
            if line.strip():
                non_empty_lines += 1

            level_matches = self.LEVEL_PATTERN.findall(line)
            for lvl in level_matches:
                normalized = "WARNING" if lvl.upper() == "WARN" else lvl.upper()
                level_counts[normalized] += 1
                if normalized in ("ERROR", "CRITICAL") and len(error_samples) < 10:
                    error_samples.append({
                        "line": line_no,
                        "level": normalized,
                        "text": line.strip()[:160],
                    })

            for email in self.EMAIL_PATTERN.findall(line):
                email_counts[email.lower()] += 1

            for ip in self.IPV4_PATTERN.findall(line):
                octets = [int(x) for x in ip.split(".")]
                if all(0 <= o <= 255 for o in octets):
                    ip_counts[ip] += 1

            for word in self.WORD_PATTERN.findall(line):
                word_counts[word.lower()] += 1

        self.report = {
            "source_file": str(self.file_path),
            "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_lines": len(self.lines),
            "non_empty_lines": non_empty_lines,
            "total_characters": total_chars,
            "log_levels": dict(level_counts.most_common()),
            "top_words": word_counts.most_common(top_n),
            "top_ips": ip_counts.most_common(top_n),
            "found_emails": email_counts.most_common(top_n),
            "error_samples": error_samples,
        }
        return self.report

    def save_report(self, output_path: Path = DEFAULT_REPORT) -> Path:
        if not self.report:
            self.analyze()
        output_path.write_text(
            json.dumps(self.report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return output_path

    def print_report(self) -> None:
        if not self.report:
            self.analyze()

        r = self.report
        print("\n" + "=" * 56)
        print("  LOG & TEXT ANALYSIS REPORT")
        print("=" * 56)
        print(f"  Source File     : {r['source_file']}")
        print(f"  Analyzed At     : {r['analyzed_at']}")
        print(f"  Total Lines     : {r['total_lines']} (Non-empty: {r['non_empty_lines']})")
        print(f"  Total Characters: {r['total_characters']}")

        print("\n--- Log Levels ---")
        if r["log_levels"]:
            for k, v in r["log_levels"].items():
                print(f"  {k:<12}: {v}")
        else:
            print("  No log levels detected.")

        print("\n--- Top Words ---")
        for word, count in r["top_words"]:
            print(f"  {word:<18}: {count}")

        print("\n--- Top IPv4 Addresses ---")
        if r["top_ips"]:
            for ip, count in r["top_ips"]:
                print(f"  {ip:<18}: {count}")
        else:
            print("  No IPv4 addresses detected.")

        if r["error_samples"]:
            print("\n--- Sample Errors (up to 10) ---")
            for err in r["error_samples"]:
                print(f"  [Line {err['line']}] ({err['level']}) {err['text']}")

        print("=" * 56)


def create_sample_log(sample_path: Path) -> None:
    sample_content = "\n".join([
        "2026-11-27 00:01:12 INFO Service started on port 8000 from 127.0.0.1",
        "2026-11-27 00:02:05 WARN High memory usage detected on worker_1 (192.168.1.14)",
        "2026-11-27 00:02:44 ERROR Connection timeout while reaching 10.0.0.55 for dev@example.com",
        "2026-11-27 00:03:19 INFO Request processed successfully in 14ms",
        "2026-11-27 00:04:01 ERROR Invalid payload received from 192.168.1.14",
        "2026-11-27 00:05:30 INFO Healthcheck ok from 127.0.0.1",
    ])
    sample_path.write_text(sample_content, encoding="utf-8")


def main() -> None:
    while True:
        print("\n=== LOG & TEXT ANALYZER ===")
        print("[1] Analyze a File")
        print("[2] Create & Analyze Sample Log File")
        print("[3] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            raw_path = input("Enter file path: ").strip().strip('"')
            analyzer = LogAndTextAnalyzer(Path(raw_path))
            try:
                analyzer.analyze(top_n=10)
                analyzer.print_report()
                save_opt = input("Save JSON report? (y/n): ").strip().lower()
                if save_opt == "y":
                    out = analyzer.save_report()
                    print(f"Saved report to: {out}")
            except (FileNotFoundError, OSError) as err:
                print(f"Error: {err}")

        elif choice == "2":
            sample_file = Path(__file__).parent / "sample_app.log"
            create_sample_log(sample_file)
            analyzer = LogAndTextAnalyzer(sample_file)
            analyzer.analyze(top_n=10)
            analyzer.print_report()
            out = analyzer.save_report()
            print(f"Sample analyzed and saved to: {out}")

        elif choice == "3":
            print("Exiting Log & Text Analyzer.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()