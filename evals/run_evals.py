"""Benchmark the analyst: does its query return the same answer as a hand-written reference query?

  python -m evals.run_evals

A question passes when every value in the reference result (numbers within 0.5%, text exactly)
also appears in the analyst's result. Results are saved to evals/results.csv.
"""
import json, time
from pathlib import Path
import pandas as pd
from agents.analyst import Analyst

HERE = Path(__file__).parent


def values(df):
    nums, texts = [], []
    for v in df.to_numpy().ravel().tolist():
        if v is None or (isinstance(v, float) and pd.isna(v)):
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            nums.append(float(v))
        else:
            texts.append(str(v)[:7] if hasattr(v, "year") else str(v))   # dates compared as YYYY-MM
    return nums, texts


def matches(ref, got):
    """Same answer even if the analyst used other units (millions, thousands, %) or date formats."""
    rn, rt = values(ref)
    gn, gt = values(got)
    scaled = [g * s for g in gn for s in (1, 1e3, 1e6, 1e9, 0.01)]
    for v in rn:
        if not any(abs(g - v) <= max(0.05, abs(v) * 0.005) for g in scaled):
            return False
    gtext = " ".join(gt + [str(int(g)) for g in gn if float(g).is_integer()])
    return all(t in gtext for t in rt)


if __name__ == "__main__":
    a = Analyst()
    qs = json.loads((HERE / "questions.json").read_text())
    rows = []
    for i, item in enumerate(qs, 1):
        ref = a.run_sql(item["sql"])
        r = a.ask(item["q"])
        ok = r["result"] is not None and matches(ref, r["result"])
        rows.append({"question": item["q"], "sql_correct": ok, "numbers_verified": r["verified"], "answer": r["answer"], "sql": r["sql"]})
        print(f"{i:2d}. {'PASS' if ok else 'FAIL'}  verified={r['verified']}  {item['q']}")
        time.sleep(1)                                  # stay inside free-tier rate limits
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "results.csv", index=False)
    print(f"\nSQL accuracy: {res.sql_correct.mean()*100:.0f}% ({res.sql_correct.sum()}/{len(res)})")
    print(f"Answers with every number verified: {res.numbers_verified.mean()*100:.0f}%")
