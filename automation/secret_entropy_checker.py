import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
ENTROPY_LOG = BASE_DIR / "entropy_checks.json"

WEAK_PATTERNS = ("1234", "qwerty", "password", "admin", "letmein", "abc123", "0000")


class SecretEntropyAnalyzer:
    def __init__(self, log_path: Path = ENTROPY_LOG):
        self.log_path = log_path

    @staticmethod
    def calculate_shannon_entropy(secret: str) -> float:
        if not secret:
            return 0.0
        length = len(secret)
        counts = Counter(secret)
        entropy = 0.0
        for cnt in counts.values():
            p = cnt / length
            entropy -= p * math.log2(p)
        return round(entropy, 3)

    def evaluate(self, label: str, secret: str) -> dict[str, Any]:
        if not secret:
            raise ValueError("Secret string cannot be empty.")

        has_lower = any(c.islower() for c in secret)
        has_upper = any(c.isupper() for c in secret)
        has_digit = any(c.isdigit() for c in secret)
        has_symbol = any(not c.isalnum() for c in secret)

        per_char_entropy = self.calculate_shannon_entropy(secret)
        estimated_total_bits = round(per_char_entropy * len(secret), 2)

        lowered = secret.lower()
        found_weak = [pat for pat in WEAK_PATTERNS if pat in lowered]

        variety_score = sum([has_lower, has_upper, has_digit, has_symbol])
        if len(secret) >= 14 and estimated_total_bits >= 55 and variety_score >= 3 and not found_weak:
            rating = "STRONG"
        elif len(secret) >= 8 and estimated_total_bits >= 32 and not found_weak:
            rating = "MODERATE"
        else:
            rating = "WEAK"

        return {
            "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "label": label.strip() or "unlabeled",
            "length": len(secret),
            "entropy_per_char_bits": per_char_entropy,
            "estimated_strength_bits": estimated_total_bits,
            "has_lower": has_lower,
            "has_upper": has_upper,
            "has_digit": has_digit,
            "has_symbol": has_symbol,
            "weak_patterns_found": found_weak,
            "rating": rating,
        }

    def save_check(self, result: dict[str, Any]) -> Path:
        history: list[dict[str, Any]] = []
        if self.log_path.exists():
            try:
                loaded = json.loads(self.log_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    history = loaded
            except (json.JSONDecodeError, OSError):
                history = []

        history.append(result)
        history = history[-100:]
        self.log_path.write_text(
            json.dumps(history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.log_path


def print_evaluation(res: dict[str, Any]) -> None:
    print("\n" + "=" * 60)
    print(f"  SECRET ENTROPY AUDIT: {res['rating']} ({res['label']})")
    print("=" * 60)
    print(f"  Length           : {res['length']} chars")
    print(f"  Char Entropy     : {res['entropy_per_char_bits']} bits/char")
    print(f"  Estimated Total  : {res['estimated_strength_bits']} bits")
    print(
        f"  Classes          : lower={res['has_lower']} | upper={res['has_upper']} | "
        f"digit={res['has_digit']} | symbol={res['has_symbol']}"
    )
    if res["weak_patterns_found"]:
        print(f"  Weak Patterns    : {', '.join(res['weak_patterns_found'])}")
    print("=" * 60)


def main() -> None:
    analyzer = SecretEntropyAnalyzer()

    while True:
        print("\n=== SECRET ENTROPY CHECKER ===")
        print("[1] Evaluate a Secret / Passphrase")
        print("[2] View Saved Audit Count")
        print("[3] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            label = input("Label (optional, e.g., api_key): ").strip()
            secret = input("Enter secret to evaluate: ")
            try:
                res = analyzer.evaluate(label, secret)
                print_evaluation(res)
                saved = analyzer.save_check(res)
                print(f"Logged metadata (without raw secret) to: {saved}")
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "2":
            count = 0
            if analyzer.log_path.exists():
                try:
                    data = json.loads(analyzer.log_path.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        count = len(data)
                except (json.JSONDecodeError, OSError):
                    count = 0
            print(f"\nSaved evaluations: {count}")

        elif choice == "3":
            print("Exiting Secret Entropy Checker.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()