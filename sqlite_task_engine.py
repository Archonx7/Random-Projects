import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "workspace_tasks.db"
EXPORT_PATH = BASE_DIR / "tasks_export.json"

VALID_STATUSES = ("todo", "in_progress", "done")
VALID_PRIORITIES = ("low", "medium", "high", "critical")


class TaskDatabaseEngine:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    priority TEXT NOT NULL DEFAULT 'medium',
                    status TEXT NOT NULL DEFAULT 'todo',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_tasks_status_priority
                ON tasks (status, priority)
                """
            )

    def add_task(self, title: str, category: str = "general", priority: str = "medium") -> int:
        clean_title = title.strip()
        clean_cat = category.strip().lower() or "general"
        clean_prio = priority.strip().lower()

        if not clean_title:
            raise ValueError("Task title cannot be empty.")
        if clean_prio not in VALID_PRIORITIES:
            raise ValueError(f"Priority must be one of: {', '.join(VALID_PRIORITIES)}")

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (title, category, priority, status, created_at, updated_at)
                VALUES (?, ?, ?, 'todo', ?, ?)
                """,
                (clean_title, clean_cat, clean_prio, now, now),
            )
            return int(cursor.lastrowid)

    def list_tasks(self, status: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM tasks WHERE 1=1"
        params: list[Any] = []

        if status:
            clean_status = status.strip().lower()
            if clean_status not in VALID_STATUSES:
                raise ValueError(f"Invalid status filter: {clean_status}")
            query += " AND status = ?"
            params.append(clean_status)

        if category:
            query += " AND lower(category) = ?"
            params.append(category.strip().lower())

        query += " ORDER BY id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def update_status(self, task_id: int, new_status: str) -> bool:
        clean_status = new_status.strip().lower()
        if clean_status not in VALID_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(VALID_STATUSES)}")

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
                (clean_status, now, task_id),
            )
            return cur.rowcount > 0

    def delete_task(self, task_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    def stats_by_status(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT status, COUNT(*) AS total
                FROM tasks
                GROUP BY status
                ORDER BY total DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def export_json(self, output_path: Path = EXPORT_PATH) -> int:
        tasks = self.list_tasks()
        payload = {
            "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "database_file": str(self.db_path),
            "task_count": len(tasks),
            "tasks": tasks,
        }
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return len(tasks)


def print_tasks(tasks: list[dict[str, Any]]) -> None:
    if not tasks:
        print("\nNo matching tasks found.")
        return
    print("\n" + "=" * 80)
    print(f"{'ID':>4}  {'STATUS':<12} {'PRIORITY':<9} {'CATEGORY':<14} {'TITLE'}")
    print("=" * 80)
    for t in tasks:
        print(
            f"{t['id']:>4}  {t['status']:<12} {t['priority']:<9} "
            f"{t['category'][:13]:<14} {t['title'][:34]}"
        )
    print("=" * 80)


def main() -> None:
    engine = TaskDatabaseEngine()

    while True:
        print("\n=== SQLITE TASK ENGINE ===")
        print("[1] Add Task")
        print("[2] List All Tasks")
        print("[3] Filter Tasks by Status")
        print("[4] Update Task Status")
        print("[5] Delete Task by ID")
        print("[6] Status Summary & Export JSON")
        print("[7] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            title = input("Task title: ").strip()
            category = input("Category (default general): ").strip() or "general"
            priority = input("Priority [low/medium/high/critical] (default medium): ").strip() or "medium"
            try:
                new_id = engine.add_task(title, category, priority)
                print(f"Created task #{new_id}.")
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "2":
            print_tasks(engine.list_tasks())

        elif choice == "3":
            status = input("Status [todo/in_progress/done]: ").strip()
            try:
                print_tasks(engine.list_tasks(status=status))
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "4":
            try:
                tid = int(input("Task ID: ").strip())
                new_st = input("New status [todo/in_progress/done]: ").strip()
                if engine.update_status(tid, new_st):
                    print("Task status updated.")
                else:
                    print("Task ID not found.")
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "5":
            try:
                tid = int(input("Task ID to delete: ").strip())
                if engine.delete_task(tid):
                    print("Task deleted.")
                else:
                    print("Task ID not found.")
            except ValueError:
                print("Please enter a valid numeric ID.")

        elif choice == "6":
            summary = engine.stats_by_status()
            print("\n--- Counts by Status ---")
            for item in summary:
                print(f"  {item['status']:<14}: {item['total']}")
            exported = engine.export_json()
            print(f"Exported {exported} task(s) to {EXPORT_PATH}")

        elif choice == "7":
            print("Closing SQLite Task Engine.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()