"""Re-run the QA checks on the translations stored in a results file.

QA is deterministic and every results file keeps each item's translation, so a
change to the QA rules can be applied to past runs without calling the model or
the retriever again. Retrieval numbers (recall, MRR) and translations are left
untouched; only the QA fields are recomputed, the same way evaluate.run_eval
computes them, and the change is recorded under "qa_rescored".

    python -m tm_rag.rescore results/*.json --note "why"
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from .evaluate import load_gold
from .index import DATA_DIR
from .qa import all_passed, run_qa
from .tbx import parse_tbx
from .tmx import parse_tmx


def rescore(result: dict, data_dir: str | Path = DATA_DIR) -> dict:
    """Return a copy of ``result`` with its QA fields recomputed under the current rules."""
    data_dir = Path(data_dir)
    by_id = {u.id: u for u in parse_tmx(data_dir / "tm.tmx")}
    terms = parse_tbx(data_dir / "terms.tbx")
    gold = {(g["query"], g["expected_id"]): g for g in load_gold(data_dir / result["gold_file"])}

    qa_passed = 0
    qa_failures = []
    check_totals: dict[str, int] = {}
    check_passed: dict[str, int] = {}
    items = []
    for item in result["items"]:
        unit = by_id.get(item["expected_id"])
        source = unit.source if unit is not None else item["query"]
        max_chars = gold.get((item["query"], item["expected_id"]), {}).get("max_chars")
        bad_json = item.get("bad_json", False)
        findings = run_qa(source, item["translation"], terms, max_chars)
        passed = all_passed(findings) and not bad_json
        for finding in findings:
            check_totals[finding.check] = check_totals.get(finding.check, 0) + 1
            if finding.passed:
                check_passed[finding.check] = check_passed.get(finding.check, 0) + 1
        failed = [f.check for f in findings if not f.passed] + (["json_output"] if bad_json else [])
        if passed:
            qa_passed += 1
        else:
            qa_failures.append(
                {"query": item["query"], "expected_id": item["expected_id"], "failed_checks": failed}
            )
        items.append({**item, "qa_passed": passed, "failed_checks": failed})

    n = len(items)
    updated = dict(result)
    updated["qa_pass_rate"] = round(qa_passed / n, 4)
    updated["qa_by_check"] = {
        check: round(check_passed.get(check, 0) / total, 4)
        for check, total in sorted(check_totals.items())
    }
    updated["qa_failures"] = qa_failures
    updated["items"] = items
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+", help="results/*.json files to rescore in place")
    parser.add_argument("--note", required=True, help="why the QA rules changed")
    args = parser.parse_args(argv)
    for path in map(Path, args.paths):
        result = json.loads(path.read_text(encoding="utf-8"))
        updated = rescore(result)
        if updated["qa_pass_rate"] != result["qa_pass_rate"] or updated["items"] != result["items"]:
            updated["qa_rescored"] = {
                "date": date.today().isoformat(),
                "note": args.note,
                "qa_pass_rate_before": result["qa_pass_rate"],
            }
            path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{path}: qa_pass_rate {result['qa_pass_rate']} -> {updated['qa_pass_rate']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
