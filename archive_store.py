"""Small JSON-backed store for Ledgerwise user and analysis history."""

import json
from datetime import datetime, timezone
from pathlib import Path


ARCHIVE_PATH = Path(__file__).resolve().parent / "outputs" / "archive.json"


def _now() -> str:
	return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_archive(path: Path = ARCHIVE_PATH) -> dict:
	if not path.exists():
		return {"users": {}}
	try:
		data = json.loads(path.read_text(encoding="utf-8"))
	except (OSError, json.JSONDecodeError):
		return {"users": {}}
	return data if isinstance(data, dict) and isinstance(data.get("users"), dict) else {"users": {}}


def save_archive(data: dict, path: Path = ARCHIVE_PATH) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf-8")


def record_analysis(
	name: str,
	filename: str,
	file_size: int,
	analysis: dict,
	goals: list[dict],
	path: Path = ARCHIVE_PATH,
) -> str:
	data = load_archive(path)
	user_key = name.strip().casefold()
	stamp = _now()
	user = data["users"].setdefault(
		user_key,
		{
			"name": name.strip(),
			"first_upload": stamp,
			"last_activity": stamp,
			"uploads": [],
			"analyses": [],
			"goals": [],
			"recommendations": [],
		},
	)
	user["name"] = name.strip()
	user["last_activity"] = stamp
	user["uploads"].append({"filename": filename, "size": file_size, "uploaded_at": stamp})
	report = analysis.get("report", {})
	user["analyses"].append(
		{
			"analyzed_at": stamp,
			"financial_score": report.get("financial_score", 0),
			"profile": report.get("profile", {}),
			"recommendations": report.get("recommendations", []),
			"goal_name": analysis.get("goal_name", ""),
			"goal_plan": report.get("goal_plan", {}),
		}
	)
	user["recommendations"].append({"recorded_at": stamp, "items": report.get("recommendations", [])})
	for goal in goals:
		if not any(item.get("id") == goal.get("id") for item in user["goals"]):
			user["goals"].append({**goal, "history": [{"recorded_at": stamp, "event": "created"}]})
		else:
			stored = next(item for item in user["goals"] if item.get("id") == goal.get("id"))
			stored.update(goal)
			stored.setdefault("history", []).append({"recorded_at": stamp, "event": "updated"})
	save_archive(data, path)
	return user_key


def delete_user(user_key: str, path: Path = ARCHIVE_PATH) -> None:
	data = load_archive(path)
	data["users"].pop(user_key, None)
	save_archive(data, path)
