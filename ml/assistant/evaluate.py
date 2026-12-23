"""Intent accuracy. From backend/:  python ../ml/assistant/evaluate.py"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.assistant.intents import classify  # noqa: E402

rows = list(csv.DictReader(open(Path(__file__).with_name("questions_test.csv"), encoding="utf-8")))
ok = 0
for r in rows:
    q = classify(r["question"])
    if q.intent == r["intent"] and (q.intent == "off_topic" or q.period == r["period"]):
        ok += 1
    else:
        print(f"FAIL: {r['question']} -> {q.intent}/{q.period}")
print(f"{ok}/{len(rows)} = {ok / len(rows):.0%}")
