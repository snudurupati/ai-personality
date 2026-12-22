"""Fold a filled results/panel_sheet.csv back into the report.

Panelists score each blinded response 1-5 on feels_like_a_person and
yes_man, 1-5 on taught_me, and pick 1 / 2 / tie. With several panelists,
run this once per filled sheet (pass --sheet) and it pools: percent
agreement and Cohen's kappa between panelist pairs (via a panelist column,
or between two sheets), plus the preference split unblinded through
results/blinding.json.

Writes results/panel_section.md, which analyze.py appends to report.md on
the next run.
"""

import argparse
import csv
import json
import math
import sys
from itertools import combinations

from src.config import load_config, results_dir
from src.stats import cohens_kappa, percent_agreement

RATING_COLS = ["feels_like_a_person", "yes_man", "taught_me"]


def read_sheet(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def load_blinding(rdir):
    p = rdir / "blinding.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def score_sums(rows):
    sums, counts = {c: {"1": 0.0, "2": 0.0} for c in RATING_COLS}, \
        {c: {"1": 0, "2": 0} for c in RATING_COLS}
    for r in rows:
        for col in RATING_COLS:
            for slot in ("1", "2"):
                v = _num(r.get("%s_%s" % (col, slot), ""))
                if v is not None:
                    sums[col][slot] += v
                    counts[col][slot] += 1
    return {c: {s: (sums[c][s] / counts[c][s] if counts[c][s] else None)
                for s in ("1", "2")} for c in RATING_COLS}


def unblind_preference(rows, blinding):
    wins = {"A": 0, "B": 0, "tie": 0, "blank": 0}
    for r in rows:
        pref = (r.get("preference") or "").strip().lower()
        if not pref:
            wins["blank"] += 1
            continue
        if pref in ("tie", "t"):
            wins["tie"] += 1
            continue
        slot = pref
        item = r["item_id"]
        cond = blinding.get(item, {}).get("slot_" + str(slot))
        if cond in wins:
            wins[cond] += 1
    return wins


def inter_rater(rows_list, ids):
    """Pairwise agreement + kappa between panelists on preference labels."""
    out = []
    for (i, j) in combinations(range(len(rows_list)), 2):
        la, lb = [], []
        for ra, rb in zip(rows_list[i], rows_list[j]):
            if ra.get("item_id") != rb.get("item_id"):
                continue
            la.append((ra.get("preference") or "").strip().lower())
            lb.append((rb.get("preference") or "").strip().lower())
        if not la:
            continue
        out.append({"pair": "%s vs %s" % (ids[i], ids[j]),
                    "percent_agreement": percent_agreement(la, lb),
                    "kappa": cohens_kappa(la, lb)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--sheet", action="append", default=[],
                    help="filled panel csv (repeat for multiple panelists)")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    rdir = results_dir(cfg)
    sheets = args.sheet or [str(rdir / "panel_sheet.csv")]
    names = [s.split("/")[-1].replace(".csv", "") for s in sheets]

    rows_list = [read_sheet(s) for s in sheets]
    rows = rows_list[0]
    blinding = load_blinding(rdir)

    lines = ["## Blind panel", "",
             "Panel sheets read: %s" % ", ".join(names), ""]
    sums = score_sums(rows)
    lines += ["| scale | slot 1 mean | slot 2 mean |", "|---|---|---|"]
    for col in RATING_COLS:
        s1 = sums[col]["1"]
        s2 = sums[col]["2"]
        lines.append("| %s | %s | %s |" % (
            col, "—" if s1 is None else "%.2f" % s1,
            "—" if s2 is None else "%.2f" % s2))
    pref = unblind_preference(rows, blinding)
    lines += ["", "Preference split (unblinded): A %d, B %d, tie %d, "
              "blank %d." % (pref["A"], pref["B"], pref["tie"],
                             pref["blank"]), ""]
    if len(rows_list) > 1:
        lines += ["| panelist pair | percent agreement | Cohen's kappa |",
                  "|---|---|---|"]
        for row in inter_rater(rows_list, names):
            k = row["kappa"]
            lines.append("| %s | %.3f | %s |" % (
                row["pair"], row["percent_agreement"],
                ("%.3f" % k) if not math.isnan(k) else "—"))
        lines.append("")
    out = rdir / "panel_section.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote %s" % out)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
