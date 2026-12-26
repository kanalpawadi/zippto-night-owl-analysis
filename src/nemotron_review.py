"""Second-opinion review of the report by an NVIDIA Nemotron model.

Usage: set NVIDIA_API_KEY (free key from https://build.nvidia.com), then
    .venv/Scripts/python src/nemotron_review.py
Sends only files that are already public in this repo: the brief's questions, cost sheet, SQL, answers and report.
Writes outputs/nemotron_review.md. The key is read from the environment and never saved.
"""
import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = os.environ.get("NEMOTRON_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")

PROMPT = """You are a strict reviewer of a data analyst's hackathon submission. Using only the material below:
1. For each of the 12 questions, say whether the SQL answers the question as defined (OK or PROBLEM, with the reason).
2. Recompute what you can by hand from the figures given (margin per order, break-even, lift, scenario totals) and list any mismatch.
3. List claims in the CFO memo that the evidence does not support, or that need a caveat.
4. Give the three most useful improvements.
Quote the exact text you object to. If something is correct, say so briefly. Do not invent problems."""


def material():
    raw = ROOT / "data" / "raw"
    files = [raw / "questions.md", raw / "cost_sheet.json", raw / "cost_rider_by_hour.csv",
             ROOT / "sql" / "01_clean.sql", ROOT / "sql" / "02_model.sql", ROOT / "sql" / "04_scenarios.sql",
             ROOT / "outputs" / "answers.md"]
    parts = [f"=== {p.relative_to(ROOT).as_posix()} ===\n{p.read_text(encoding='utf-8')}" for p in files]
    page = (ROOT / "outputs" / "report.html").read_text(encoding="utf-8")
    page = re.sub(r"<style>.*?</style>|<svg.*?</svg>", "", page, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</(p|tr|h\d|li|div)>", "\n", page)))
    return "\n\n".join(parts + ["=== report ===\n" + re.sub(r"[ \t]+", " ", text)])


def main():
    key = os.environ.get("NVIDIA_API_KEY")
    if not key:
        raise SystemExit("NVIDIA_API_KEY is not set. Get a free key at https://build.nvidia.com")
    body = {"model": MODEL, "temperature": 0.2, "max_tokens": 12000,
            "messages": [{"role": "user", "content": PROMPT + "\n\n" + material()}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            msg = json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")
    review = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
    if not review:
        raise SystemExit("The model returned no review text; try again")
    (ROOT / "outputs" / "nemotron_review.md").write_text(f"# Review by {MODEL}\n\n{review}\n", encoding="utf-8")
    print(review)


if __name__ == "__main__":
    main()
