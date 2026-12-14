"""Local, quota-free check that dates in the narration appear in the cited sources.

This does not prove the script is true. It catches the most common failure of
AI-written history: a confident year that none of the cited evidence contains.
"""
from __future__ import annotations

import re

from .core import read_json, save_json

YEAR = re.compile(
    r"\b(?:(\d{1,4})\s*(BCE|BC|CE|AD)\b|(?:AD|CE)\s+(\d{1,4})\b|(1\d{3}|20\d{2})(s)?\b)",
    re.I,
)


def years(text):
    """Return the distinct year mentions in text, as (label, search_patterns)."""
    found = {}
    for match in YEAR.finditer(text or ""):
        era_number, era, prefixed, plain, decade = match.groups()
        if era_number:
            label = f"{era_number} {era.upper()}"
            # Sources write eras several ways: 330 BC, 330 BCE, 330 B.C.
            patterns = [rf"\b{era_number}\s*(?:BCE|BC|B\.C\.|B\.C\.E\.|CE|AD|A\.D\.|C\.E\.)"]
            if era.upper() in ("AD", "CE"):
                patterns.append(rf"\b{era_number}\b")
        elif prefixed:
            label = f"AD {prefixed}"
            patterns = [rf"\b{prefixed}\b"]
        elif decade:
            label = plain + "s"
            # "the 1970s" is supported by any year in that decade.
            patterns = [rf"\b{plain[:3]}\d\b"]
        else:
            label = plain
            patterns = [rf"\b{plain}\b"]
        found.setdefault(label, patterns)
    return found


def _contains(patterns, text):
    return any(re.search(p, text, re.I) for p in patterns)


def check(script, evidence):
    sources = {s["id"]: s.get("extract", "") for s in evidence.get("sources", [])}
    everything = "\n".join(sources.values())
    findings = []
    for scene in script.get("scenes", []):
        cited = "\n".join(sources.get(sid, "") for sid in scene.get("source_ids", []))
        text = scene.get("narration", "") + "\n" + str(scene.get("date_label", ""))
        for label, patterns in years(text).items():
            if _contains(patterns, cited):
                status = "supported"
            elif _contains(patterns, everything):
                status = "in_other_source"
            else:
                status = "unsupported"
            findings.append({"scene_id": scene.get("scene_id"), "chapter": scene.get("chapter"),
                             "date": label, "status": status, "cited_sources": scene.get("source_ids", [])})
    unsupported = [f for f in findings if f["status"] == "unsupported"]
    return {
        "checked_dates": len(findings),
        "supported": sum(f["status"] == "supported" for f in findings),
        "in_other_source": sum(f["status"] == "in_other_source" for f in findings),
        "unsupported": len(unsupported),
        "passed": not unsupported,
        "findings": findings,
        "note": "Dates only, checked against the stored source extracts. A person should still "
                "check names, numbers and claims before publishing.",
    }


def run(work, output):
    """Write fact-check.json beside the film. Never spends provider quota."""
    script_path, research_path = work / "script.json", work / "research.json"
    if not script_path.exists() or not research_path.exists():
        return None
    report = check(read_json(script_path), read_json(research_path))
    save_json(output / "fact-check.json", report)
    for finding in report["findings"]:
        if finding["status"] == "unsupported":
            print(f"FACT CHECK: scene {finding['scene_id']} says {finding['date']}, "
                  "which no stored source contains. Verify before publishing.", flush=True)
    return report
