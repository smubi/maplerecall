#!/usr/bin/env python3
"""Lightweight schema, integrity, and XSS-hygiene validator for MapleRecall seed & PocketBase files."""
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
XSS_RE = re.compile(r"(<script\b|javascript:|on\w+\s*=)", re.IGNORECASE)

errors = []


def check_xss(value, label):
    if isinstance(value, str) and XSS_RE.search(value):
        errors.append(f"XSS pattern in {label}: {value[:80]!r}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            check_xss(item, f"{label}[{i}]")
    elif isinstance(value, dict):
        for k, v in value.items():
            check_xss(v, f"{label}.{k}")


# 1. Validate PocketBase schema JSON
schema_path = os.path.join(BASE, "maplerecall_pocketbase_schema.json")
with open(schema_path, "r", encoding="utf-8") as f:
    schema = json.load(f)

by_name = {c["name"]: c for c in schema}
for req in ["users", "chapters", "questions", "user_card_state"]:
    if req not in by_name:
        errors.append(f"Missing collection: {req}")

users = by_name.get("users", {})
if '@request.body.role = "learner"' not in (users.get("createRule") or ""):
    errors.append("users.createRule does not restrict self-assigned role to learner")
if "@request.body.role = role" not in (users.get("updateRule") or ""):
    errors.append("users.updateRule does not block role privilege escalation")

for col in ["chapters", "questions"]:
    c = by_name.get(col, {})
    for rule_name in ["createRule", "updateRule", "deleteRule"]:
        if '@request.auth.role = "admin"' not in (c.get(rule_name) or ""):
            errors.append(f"{col}.{rule_name} must require admin role")

# 2. Validate seed questions JSON
q_path = os.path.join(BASE, "maplerecall_seed_questions.json")
with open(q_path, "r", encoding="utf-8") as f:
    questions = json.load(f)

seen_qids = set()
ch_counts = {}
for idx, q in enumerate(questions):
    qid = q.get("qid")
    if not qid or qid in seen_qids:
        errors.append(f"Invalid or duplicate qid at index {idx}: {qid!r}")
    seen_qids.add(qid)
    ch = q.get("chapter")
    if not isinstance(ch, int) or not (1 <= ch <= 10):
        errors.append(f"{qid}: invalid chapter {ch!r}")
    else:
        ch_counts[ch] = ch_counts.get(ch, 0) + 1
    opts = q.get("options_json")
    ans = q.get("answer_index")
    if not isinstance(opts, list) or len(opts) < 2:
        errors.append(f"{qid}: options_json must have >= 2 options")
    elif not isinstance(ans, int) or not (0 <= ans < len(opts)):
        errors.append(f"{qid}: answer_index {ans!r} out of range")
    for req_field in ["topic", "prompt", "explanation"]:
        if not q.get(req_field):
            errors.append(f"{qid}: missing {req_field}")
    check_xss(q, f"question.{qid}")

# 3. Validate seed chapters JSON
c_path = os.path.join(BASE, "maplerecall_seed_chapters.json")
with open(c_path, "r", encoding="utf-8") as f:
    chapters = json.load(f)

valid_qc_types = {"tf", "blank", "chips", "choice", "text"}
qc_total = 0
seen_ch = set()
for ch in chapters:
    num = ch.get("num")
    if not isinstance(num, int) or not (1 <= num <= 10) or num in seen_ch:
        errors.append(f"Invalid or duplicate chapter num: {num!r}")
    seen_ch.add(num)
    if not ch.get("title") or not ch.get("summary"):
        errors.append(f"Chapter {num}: missing title or summary")
    for i, qc in enumerate(ch.get("quick_checks_json") or []):
        qc_total += 1
        if qc.get("type") not in valid_qc_types:
            errors.append(f"Chapter {num} quick check {i}: invalid type {qc.get('type')!r}")
        if not qc.get("q") or not qc.get("a"):
            errors.append(f"Chapter {num} quick check {i}: missing q or a")
    check_xss(ch, f"chapter.{num}")

if seen_ch != set(range(1, 11)):
    errors.append(f"Chapters incomplete: {sorted(seen_ch)}")

if errors:
    print("VALIDATION FAILED:")
    for e in errors:
        print(" -", e)
    sys.exit(1)

print("VALIDATION PASSED: 0 errors")
print(f"Schema collections: {len(schema)} (P0 role rules locked)")
print(f"Questions: {len(questions)} (chapter counts: {dict(sorted(ch_counts.items()))})")
print(f"Chapters: {len(chapters)} | Embedded H5P quick checks: {qc_total}")
