import json
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
SUBS_FILE = BASE_DIR / "subscriptions.json"


class RecurringExpenseTracker:
    def __init__(self, storage_path: Path = SUBS_FILE):
        self.storage_path = storage_path
        self.items: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if not self.storage_path.exists():
            return []
        try:
            raw = self.storage_path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save(self) -> None:
        self.storage_path.write_text(
            json.dumps(self.items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_item(self, name: str, amount: float, billing_cycle: str = "monthly", active: bool = True) -> dict[str, Any]:
        clean_name = name.strip()
        cycle = billing_cycle.strip().lower()
        if not clean_name:
            raise ValueError("Expense name cannot be empty.")
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        if cycle not in ("monthly", "yearly"):
            raise ValueError("Billing cycle must be 'monthly' or 'yearly'.")

        next_id = max((int(x.get("id", 0)) for x in self.items), default=0) + 1
        entry = {
            "id": next_id,
            "name": clean_name,
            "amount": round(float(amount), 2),
            "cycle": cycle,
            "active": bool(active),
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.items.append(entry)
        self._save()
        return entry

    def toggle_active(self, item_id: int) -> bool:
        for item in self.items:
            if int(item.get("id", -1)) == item_id:
                item["active"] = not bool(item.get("active", True))
                self._save()
                return True
        return False

    def calculate_totals(self) -> dict[str, float]:
        monthly_equivalent = 0.0
        for item in self.items:
            if not item.get("active", True):
                continue
            amt = float(item.get("amount", 0.0))
            if item.get("cycle") == "yearly":
                monthly_equivalent += amt / 12.0
            else:
                monthly_equivalent += amt

        return {
            "active_monthly_total": round(monthly_equivalent, 2),
            "active_yearly_total": round(monthly_equivalent * 12.0, 2),
        }


def print_items(items: list[dict[str, Any]]) -> None:
    if not items:
        print("\nNo recurring items found.")
        return
    print("\n" + "=" * 66)
    print(f"{'ID':>4}  {'STATE':<8} {'CYCLE':<9} {'AMOUNT':>10}  {'NAME'}")
    print("=" * 66)
    for it in items:
        state = "ACTIVE" if it.get("active", True) else "PAUSED"
        print(
            f"{it['id']:>4}  {state:<8} {it['cycle']:<9} "
            f"{float(it['amount']):>10.2f}  {it['name'][:26]}"
        )
    print("=" * 66)


def main() -> None:
    tracker = RecurringExpenseTracker()

    while True:
        print("\n=== RECURRING EXPENSE TRACKER ===")
        print("[1] Add Recurring Expense")
        print("[2] List All Items & Totals")
        print("[3] Toggle Active / Paused by ID")
        print("[4] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            name = input("Service / Expense name: ").strip()
            raw_amt = input("Amount (e.g., 249.90): ").strip().replace(",", ".")
            cycle = input("Cycle [monthly/yearly] (default monthly): ").strip() or "monthly"
            try:
                amt = float(raw_amt)
                created = tracker.add_item(name, amt, cycle)
                print(f"Added #{created['id']} ({created['name']} - {created['amount']} / {created['cycle']})")
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "2":
            print_items(tracker.items)
            totals = tracker.calculate_totals()
            print(
                f"Active Monthly Equivalent: {totals['active_monthly_total']:.2f} | "
                f"Active Yearly Total: {totals['active_yearly_total']:.2f}"
            )

        elif choice == "3":
            try:
                iid = int(input("Item ID: ").strip())
                if tracker.toggle_active(iid):
                    print("Item state toggled.")
                else:
                    print("Item ID not found.")
            except ValueError:
                print("Please enter a valid numeric ID.")

        elif choice == "4":
            print("Exiting Recurring Expense Tracker.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()