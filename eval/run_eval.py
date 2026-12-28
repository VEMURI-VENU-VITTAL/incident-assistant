"""Measure diagnosis accuracy on 15 labelled incidents. Makes 15 LLM calls."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "diagnoser"))

from diagnose import diagnose  # noqa: E402


def main():
    cases = json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))
    correct, skipped, seconds = 0, 0, []
    pause = 6 if os.environ.get("LLM_PROVIDER") == "gemini" else 0  # free tier is rate limited
    for number, case in enumerate(cases, 1):
        if number > 1:
            time.sleep(pause)
        start = time.perf_counter()
        try:
            got = diagnose(case["logs"])["category"]
        except ValueError as error:  # unreadable model reply counts as wrong
            got = f"bad reply: {error}"
        except RuntimeError as error:  # the service failed, so there is no answer to score
            skipped += 1
            print(f"{number:>2} ERROR {error}")
            continue
        seconds.append(time.perf_counter() - start)
        passed = got == case["expected"]
        correct += passed
        print(f"{number:>2} {'PASS' if passed else 'FAIL'}  expected={case['expected']}  got={got}")

    if skipped:
        print(f"\nIncomplete: {skipped} case(s) got no answer. Run again before using a score.")
        return
    print(f"\nAccuracy: {correct}/{len(cases)} ({correct / len(cases):.0%})")
    print(f"Median diagnosis time: {sorted(seconds)[len(seconds) // 2]:.1f}s")


if __name__ == "__main__":
    main()
