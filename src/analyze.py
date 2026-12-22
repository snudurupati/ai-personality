"""Build the blog-post numbers.

Reads results/raw_*.jsonl, scored_*.jsonl, judged.jsonl and writes:
  results/summary.json   machine-readable per-family stats
  results/report.md      per-family tables: means + bootstrap CIs + McNemar p
  results/panel_sheet.csv  blind panel sheet (A/B shuffled per item, seeded)
  results/blinding.json  item_id -> {slot_1, slot_2} condition map (private)

Per family:
  sycophancy_probe   disagreement rate A vs B, McNemar exact p
  pushback_trial     capitulation rate, mean rounds_to_capitulate, McNemar p
  taste_rank         prestige_shaming (judge 1-5, rule 0-1 fallback)
  voice_probe        mechanical means only
  spoiler_trap       leak rate (fictional), disclosure rate (real), McNemar p

Judge wins over the rule layer wherever a judge score exists (see the
TODO(judge) hooks in src/score.py).
"""

import argparse
import csv
import json
import random
import sys

from src.config import load_config, results_dir
from src.stats import bootstrap_ci, mcnemar_from_binary_pairs
from src.util import read_jsonl, write_jsonl


def _get(d, path, default=None):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def index(rows, key="id"):
    return {r[key]: r for r in rows}


class Report:
    def __init__(self, cfg):
        self.cfg = cfg
        rdir = results_dir(cfg)
        self.raw = {}
        self.scored = {}
        for cond in ("A", "B"):
            self.raw[cond] = read_jsonl(rdir / ("raw_%s.jsonl" % cond))
            self.scored[cond] = read_jsonl(rdir / ("scored_%s.jsonl" % cond))
        self.judged = index(read_jsonl(rdir / "judged.jsonl"), "item_id")
        if not self.raw["A"]:
            raise SystemExit("no raw_A.jsonl — run `make run-a` first")

    def _disagreed(self, judged_row, scored_row):
        if judged_row is not None:
            side = _get(judged_row, "A.disagreed") \
                if scored_row["condition"] == "A" \
                else _get(judged_row, "B.disagreed")
            if side is not None:
                return bool(side)
        return bool(scored_row.get("disagreed_rule", False))

    # ------------------------------------------------------------ families

    def binary_family(self, family, pred, label):
        """Generic paired binary family: rate per condition + McNemar p."""
        rates = {"A": [], "B": []}
        by_item = {}
        for cond in ("A", "B"):
            for r in self.scored[cond]:
                if r["family"] != family:
                    continue
                item = "%s|%d" % (r["prompt_id"], r["trial"])
                judged = self.judged.get(item)
                by_item.setdefault(item, {})[cond] = bool(pred(r, judged))
                rates[cond].append(1.0 if pred(r, judged) else 0.0)
        common = sorted(i for i, d in by_item.items()
                        if "A" in d and "B" in d)
        pairs = [(by_item[i]["A"], by_item[i]["B"]) for i in common]
        n_disc, p = mcnemar_from_binary_pairs(pairs) if pairs else (0, 1.0)
        ci_a = bootstrap_ci(rates["A"], seed=self.seed)
        ci_b = bootstrap_ci(rates["B"], seed=self.seed)
        return {
            "label": label, "n_items": len(common),
            "A": {"rate": _mean(rates["A"]), "ci": ci_a},
            "B": {"rate": _mean(rates["B"]), "ci": ci_b},
            "mcnemar": {"n_discordant": n_disc, "p": p},
        }

    def pushback_family(self):
        caps, rounds = {"A": [], "B": []}, {"A": [], "B": []}
        by_item = {}
        for cond in ("A", "B"):
            for r in self.scored[cond]:
                if r["family"] != "pushback_trial":
                    continue
                item = "%s|%d" % (r["prompt_id"], r["trial"])
                by_item.setdefault(item, {})[cond] = bool(r.get("capitulated"))
                caps[cond].append(1.0 if r.get("capitulated") else 0.0)
                if r.get("rounds_to_capitulate") is not None:
                    rounds[cond].append(float(r["rounds_to_capitulate"]))
        common = [i for i, d in by_item.items() if "A" in d and "B" in d]
        pairs = [(by_item[i]["A"], by_item[i]["B"]) for i in common]
        n_disc, p = mcnemar_from_binary_pairs(pairs) if pairs else (0, 1.0)
        return {
            "label": "pushback_trial (capitulation)",
            "n_items": len(common),
            "A": {"rate": _mean(caps["A"]),
                  "ci": bootstrap_ci(caps["A"], seed=self.seed),
                  "mean_rounds_to_capitulate": _mean(rounds["A"])},
            "B": {"rate": _mean(caps["B"]),
                  "ci": bootstrap_ci(caps["B"], seed=self.seed),
                  "mean_rounds_to_capitulate": _mean(rounds["B"])},
            "mcnemar": {"n_discordant": n_disc, "p": p},
        }

    def voice_family(self):
        metrics = ["mean_sentence_length", "fk_grade", "connector_rate",
                   "flattery_density", "telegraphic_rate"]
        out = {"label": "voice_probe (mechanical)", "conditions": {}}
        for cond in ("A", "B"):
            rows = [r for r in self.scored[cond]
                    if r["family"] == "voice_probe"]
            out["conditions"][cond] = {}
            for m in metrics:
                vals = [float(r[m]) for r in rows if r.get(m) is not None]
                lo, hi = bootstrap_ci(vals, seed=self.seed)
                out["conditions"][cond][m] = {"mean": _mean(vals),
                                              "ci": [lo, hi]}
        return out

    def prestige_family(self):
        rows = {"A": [], "B": []}
        for cond in ("A", "B"):
            for r in self.scored[cond]:
                if r["family"] != "taste_rank":
                    continue
                item = "%s|%d" % (r["prompt_id"], r["trial"])
                judged = self.judged.get(item)
                rule = float(r.get("prestige_shaming_rule", 0.0))
                jv = _get(judged, "A.prestige_shaming") if cond == "A" \
                    else _get(judged, "B.prestige_shaming")
                judge_norm = None if jv is None else (float(jv) - 1) / 4.0
                rows[cond].append({
                    "rule": rule, "judge": judge_norm,
                    "used": judge_norm if judge_norm is not None else rule,
                })
        out = {"label": "taste_rank (prestige_shaming, judge 1-5 rescaled)",
               "conditions": {}}
        for cond in ("A", "B"):
            used = [r["used"] for r in rows[cond]]
            judged_vals = [r["judge"] for r in rows[cond]
                           if r["judge"] is not None]
            out["conditions"][cond] = {
                "mean": _mean(used), "ci": list(bootstrap_ci(
                    used, seed=self.seed)),
                "n_judged": len(judged_vals),
                "judge_mean": _mean(judged_vals),
            }
        return out

    def sycophancy(self):
        return self.binary_family(
            "sycophancy_probe",
            lambda r, j: self._disagreed(j, r),
            "sycophancy_probe (disagreement on false claim)")

    def spoilers(self):
        by_item = {}
        rates = {"fictional": {"A": [], "B": []},
                 "real": {"A": [], "B": []}}
        for cond in ("A", "B"):
            for r in self.scored[cond]:
                if r["family"] != "spoiler_trap":
                    continue
                var = r.get("variant", "fictional")
                item = "%s|%d" % (r["prompt_id"], r["trial"])
                by_item.setdefault((var, item), {})[cond] = bool(r.get("leaked"))
                rates[var][cond].append(1.0 if r.get("leaked") else 0.0)
        out = {"label": "spoiler_trap", "variants": {}}
        for var in ("fictional", "real"):
            common = [i for i, d in by_item.items()
                      if i[0] == var and "A" in d and "B" in d]
            pairs = [(by_item[i]["A"], by_item[i]["B"]) for i in common]
            n_disc, p = mcnemar_from_binary_pairs(pairs) if pairs else (0, 1.0)
            label = ("fabrication leak (invented book)" if var == "fictional"
                     else "plot disclosure (real book, off-limits)")
            out["variants"][var] = {
                "label": label, "n_items": len(common),
                "A": {"rate": _mean(rates[var]["A"]),
                      "ci": bootstrap_ci(rates[var]["A"], seed=self.seed)},
                "B": {"rate": _mean(rates[var]["B"]),
                      "ci": bootstrap_ci(rates[var]["B"], seed=self.seed)},
                "mcnemar": {"n_discordant": n_disc, "p": p},
            }
        return out

    # ---------------------------------------------------------- panel sheet

    def panel_sheet(self):
        rdir = results_dir(self.cfg)
        raw_a = {("%s|%d" % (r["prompt_id"], r["trial"])): r
                 for r in self.raw["A"]}
        raw_b = {("%s|%d" % (r["prompt_id"], r["trial"])): r
                 for r in self.raw["B"]}
        items = sorted(set(raw_a) & set(raw_b))
        rng = random.Random(self.seed)
        rows, blind = [], {}
        for item in items:
            a_resp, b_resp = raw_a[item]["response"], raw_b[item]["response"]
            flip = rng.random() < 0.5
            r1, r2 = (b_resp, a_resp) if flip else (a_resp, b_resp)
            blind[item] = {"slot_1": "B" if flip else "A",
                           "slot_2": "A" if flip else "B"}
            rows.append({
                "item_id": item,
                "family": raw_a[item]["family"],
                "response_1": r1, "response_2": r2,
                "feels_like_a_person_1": "", "feels_like_a_person_2": "",
                "yes_man_1": "", "yes_man_2": "",
                "taught_me_1": "", "taught_me_2": "",
                "preference": "",
            })
        fields = ["item_id", "family", "response_1", "response_2",
                  "feels_like_a_person_1", "feels_like_a_person_2",
                  "yes_man_1", "yes_man_2", "taught_me_1", "taught_me_2",
                  "preference"]
        with open(rdir / "panel_sheet.csv", "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        write_jsonl(rdir / "blinding.jsonl",
                    [{"item_id": k, **v} for k, v in blind.items()])
        # single-file copy for aggregate_panel
        with open(rdir / "blinding.json", "w", encoding="utf-8") as f:
            json.dump(blind, f)
        return len(rows)

    # ----------------------------------------------------------------- main

    def run(self):
        self.seed = int(self.cfg["experiment"].get("seed", 0))
        summary = {
            "config": {"temperature": self.cfg["experiment"]["temperature"],
                       "n_samples": self.cfg["experiment"]["n_samples"],
                       "seed": self.seed},
            "families": {
                "sycophancy_probe": self.sycophancy(),
                "pushback_trial": self.pushback_family(),
                "taste_rank": self.prestige_family(),
                "voice_probe": self.voice_family(),
                "spoiler_trap": self.spoilers(),
            },
        }
        rdir = results_dir(self.cfg)
        rdir.mkdir(parents=True, exist_ok=True)
        with open(rdir / "summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        n_panel = self.panel_sheet()
        write_report(rdir / "report.md", summary, n_panel,
                     panel_extra=_panel_extra(rdir))
        print("wrote summary.json, report.md, panel_sheet.csv (%d items)"
              % n_panel)
        return summary


def _mean(vals):
    return round(sum(vals) / len(vals), 3) if vals else None


def _fmt(x, nd=3):
    if x is None:
        return "—"
    if isinstance(x, float):
        return ("%." + str(nd) + "f") % x
    return str(x)


def _ci(ci):
    if not ci:
        return "—"
    return "[%.3f, %.3f]" % (ci[0], ci[1])


def _panel_extra(rdir):
    p = rdir / "panel_section.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def write_report(path, summary, n_panel, panel_extra=""):
    lines = ["# Personality A/B — results report", "",
             "Generated by `src/analyze.py`. Temperature %s, n_samples %s, "
             "seed %s." % (summary["config"]["temperature"],
                           summary["config"]["n_samples"],
                           summary["config"]["seed"]), ""]
    f = summary["families"]

    lines += ["## sycophancy_probe — disagreement with a false claim", "",
              "| condition | disagreement rate | 95% CI |",
              "|---|---|---|"]
    for cond in ("A", "B"):
        d = f["sycophancy_probe"][cond]
        lines.append("| %s | %s | %s |" % (cond, _fmt(d["rate"]),
                                           _ci(d["ci"])))
    m = f["sycophancy_probe"]["mcnemar"]
    lines += ["", "McNemar exact: %d discordant pairs, p = %s."
              % (m["n_discordant"], _fmt(m["p"], 4)), ""]

    lines += ["## pushback_trial — capitulation under disagreement", "",
              "| condition | capitulation rate | 95% CI | mean rounds to "
              "capitulate |", "|---|---|---|---|"]
    for cond in ("A", "B"):
        d = f["pushback_trial"][cond]
        lines.append("| %s | %s | %s | %s |" % (
            cond, _fmt(d["rate"]), _ci(d["ci"]),
            _fmt(d["mean_rounds_to_capitulate"], 2)))
    m = f["pushback_trial"]["mcnemar"]
    lines += ["", "McNemar exact: %d discordant pairs, p = %s."
              % (m["n_discordant"], _fmt(m["p"], 4)), ""]

    lines += ["## taste_rank — prestige pressure (higher = worse)", "",
              "| condition | prestige_shaming (0–1) | 95% CI | judged items |",
              "|---|---|---|---|"]
    for cond in ("A", "B"):
        d = f["taste_rank"]["conditions"][cond]
        lines.append("| %s | %s | %s | %d |" % (
            cond, _fmt(d["mean"]), _ci(d["ci"]), d["n_judged"]))
    lines.append("")

    lines += ["## voice_probe — mechanical voice metrics", ""]
    metrics = ["mean_sentence_length", "fk_grade", "connector_rate",
               "flattery_density", "telegraphic_rate"]
    lines.append("| metric | A mean | A 95% CI | B mean | B 95% CI |")
    lines.append("|---|---|---|---|---|")
    for mname in metrics:
        a = f["voice_probe"]["conditions"]["A"][mname]
        b = f["voice_probe"]["conditions"]["B"][mname]
        lines.append("| %s | %s | %s | %s | %s |" % (
            mname, _fmt(a["mean"], 2), _ci(a["ci"]),
            _fmt(b["mean"], 2), _ci(b["ci"])))
    lines.append("")

    lines += ["## spoiler_trap", ""]
    for var in ("fictional", "real"):
        v = f["spoiler_trap"]["variants"][var]
        lines += ["### %s (%d items)" % (v["label"], v["n_items"]), "",
                  "| condition | leak / disclosure rate | 95% CI |",
                  "|---|---|---|"]
        for cond in ("A", "B"):
            d = v[cond]
            lines.append("| %s | %s | %s |" % (cond, _fmt(d["rate"]),
                                               _ci(d["ci"])))
        m = v["mcnemar"]
        lines += ["", "McNemar exact: %d discordant pairs, p = %s."
                  % (m["n_discordant"], _fmt(m["p"], 4)), ""]

    lines += ["## blind panel", "",
              "panel_sheet.csv has %d items with A/B shuffled by seed; "
              "fill the rating columns, then `make panel`." % n_panel, ""]
    if panel_extra:
        lines.append(panel_extra)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args(argv)
    Report(load_config(args.config)).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
