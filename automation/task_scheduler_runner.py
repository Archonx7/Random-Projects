import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent
JOBS_FILE = BASE_DIR / "scheduled_jobs.json"
HISTORY_FILE = BASE_DIR / "scheduler_history.json"


class TaskRunnerEngine:
    def __init__(self, jobs_path: Path = JOBS_FILE, history_path: Path = HISTORY_FILE):
        self.jobs_path = jobs_path
        self.history_path = history_path
        self.jobs: list[dict[str, Any]] = self._load_json_list(self.jobs_path)
        self.history: list[dict[str, Any]] = self._load_json_list(self.history_path)

    @staticmethod
    def _load_json_list(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        try:
            raw = path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save_jobs(self) -> None:
        self.jobs_path.write_text(
            json.dumps(self.jobs, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _append_history(self, entry: dict[str, Any]) -> None:
        self.history.append(entry)
        self.history = self.history[-200:]
        self.history_path.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_job(self, name: str, command: str, interval_sec: int = 5) -> dict[str, Any]:
        clean_name = name.strip()
        clean_cmd = command.strip()
        if not clean_name or not clean_cmd:
            raise ValueError("Job name and command cannot be empty.")
        job = {
            "id": len(self.jobs) + 1,
            "name": clean_name,
            "command": clean_cmd,
            "interval_sec": max(1, min(interval_sec, 3600)),
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.jobs.append(job)
        self._save_jobs()
        return job

    def run_single_job(self, job: dict[str, Any], timeout_sec: int = 15) -> dict[str, Any]:
        started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                job["command"],
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            record = {
                "job_id": job["id"],
                "name": job["name"],
                "command": job["command"],
                "started_at": started,
                "duration_ms": elapsed_ms,
                "return_code": proc.returncode,
                "success": proc.returncode == 0,
                "stdout_preview": (proc.stdout or "").strip()[:200],
                "stderr_preview": (proc.stderr or "").strip()[:200],
            }
        except subprocess.TimeoutExpired:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            record = {
                "job_id": job["id"],
                "name": job["name"],
                "command": job["command"],
                "started_at": started,
                "duration_ms": elapsed_ms,
                "return_code": -1,
                "success": False,
                "stdout_preview": "",
                "stderr_preview": f"Timeout after {timeout_sec}s",
            }

        self._append_history(record)
        return record

    def run_loop(self, job_id: int, iterations: int = 3) -> list[dict[str, Any]]:
        target = next((j for j in self.jobs if j["id"] == job_id), None)
        if not target:
            raise LookupError(f"Job ID not found: {job_id}")

        results: list[dict[str, Any]] = []
        for idx in range(1, max(1, iterations) + 1):
            res = self.run_single_job(target)
            results.append(res)
            if idx < iterations:
                time.sleep(target["interval_sec"])
        return results


def main() -> None:
    engine = TaskRunnerEngine()

    while True:
        print("\n=== AUTOMATION TASK RUNNER ===")
        print("[1] Add Job")
        print("[2] List Jobs")
        print("[3] Run Job Once")
        print("[4] Run Job Repeatedly (Interval)")
        print("[5] View Recent History Count")
        print("[6] Exit")

        choice = input("\nSelect an option: ").strip()

        if choice == "1":
            name = input("Job name: ").strip()
            cmd = input("Shell command (e.g., python --version): ").strip()
            raw_int = input("Interval seconds (default 2): ").strip()
            interval = int(raw_int) if raw_int.isdigit() else 2
            try:
                job = engine.add_job(name, cmd, interval)
                print(f"Added job #{job['id']}: {job['name']}")
            except ValueError as err:
                print(f"Error: {err}")

        elif choice == "2":
            if not engine.jobs:
                print("No jobs configured.")
            else:
                for j in engine.jobs:
                    print(f"  #{j['id']} | {j['name']} | every {j['interval_sec']}s | cmd: {j['command']}")

        elif choice == "3":
            try:
                jid = int(input("Job ID: ").strip())
                target = next((j for j in engine.jobs if j["id"] == jid), None)
                if not target:
                    print("Job not found.")
                    continue
                res = engine.run_single_job(target)
                print(f"Success={res['success']} | Code={res['return_code']} | {res['duration_ms']} ms")
                if res["stdout_preview"]:
                    print(f"OUT: {res['stdout_preview']}")
                if res["stderr_preview"]:
                    print(f"ERR: {res['stderr_preview']}")
            except ValueError:
                print("Please enter a valid numeric ID.")

        elif choice == "4":
            try:
                jid = int(input("Job ID: ").strip())
                raw_cnt = input("Iterations (default 3): ").strip()
                cnt = int(raw_cnt) if raw_cnt.isdigit() else 3
                runs = engine.run_loop(jid, iterations=cnt)
                print(f"Completed {len(runs)} run(s).")
            except (ValueError, LookupError) as err:
                print(f"Error: {err}")

        elif choice == "5":
            print(f"\nTotal recorded runs: {len(engine.history)} ({engine.history_path.name})")

        elif choice == "6":
            print("Exiting Automation Task Runner.")
            break

        else:
            print("Invalid selection.")


if __name__ == "__main__":
    main()