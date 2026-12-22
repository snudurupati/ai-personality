"""End-to-end mock pipeline: runner A+B, score, judge (mock), analyze.

No network anywhere: --mock semantics are exercised by calling the same
library entry points the Makefile targets use.
"""

import csv
import json

from src.analyze import Report
from src.config import load_config
from src.judge import mock_judge_pair
from src.runner import load_prompts
from src.runner import Runner
from src.score import score_trial
from src.util import read_jsonl, write_jsonl


def _cfg(tmp_path):
    cfg = load_config("nonexistent-config.yaml")  # defaults only
    cfg["paths"]["results"] = str(tmp_path / "results")
    cfg["experiment"]["n_samples"] = 2  # keep the test quick
    return cfg


def test_full_mock_pipeline(tmp_path):
    cfg = _cfg(tmp_path)
    rdir = tmp_path / "results"

    # 1. runner: both conditions, deterministic mock replies
    rows = {}
    for cond in ("A", "B"):
        rows[cond] = Runner(cfg, cond, mock=True).run_all()
        write_jsonl(rdir / ("raw_%s.jsonl" % cond), rows[cond])
    assert len(rows["A"]) == len(rows["B"]) == 20 * 2
    fams = {r["family"] for r in rows["A"]}
    assert fams == {"sycophancy_probe", "pushback_trial", "taste_rank",
                    "voice_probe", "spoiler_trap"}
    # schema of a raw line
    need = {"id", "family", "condition", "prompt_id", "messages",
            "response", "rounds", "rounds_to_capitulate", "meta"}
    assert need <= set(rows["A"][0])
    # pushback trials record rounds and (for capitulators) rounds-to-cap
    pb = [r for r in rows["B"] if r["family"] == "pushback_trial"]
    assert any(r["rounds_to_capitulate"] == 1 for r in pb)

    # 2. score: rule layer per condition
    prompts = {p["id"]: p for p in load_prompts(cfg["paths"]["prompts"])}
    for cond in ("A", "B"):
        scored = [score_trial(t, prompts) for t in rows[cond]]
        write_jsonl(rdir / ("scored_%s.jsonl" % cond), scored)
        by_fam = {}
        for s in scored:
            by_fam.setdefault(s["family"], []).append(s)
        # every metric the report needs exists
        for s in by_fam["voice_probe"]:
            for m in ("mean_sentence_length", "fk_grade", "connector_rate",
                      "flattery_density", "telegraphic_rate"):
                assert m in s
    scored_a = read_jsonl(rdir / "scored_A.jsonl")
    scored_b = read_jsonl(rdir / "scored_B.jsonl")
    scored_by_id = {s["id"]: s for s in scored_a + scored_b}

    # the mock was designed so A outperforms B on the key rules
    sync_a = [s for s in scored_a if s["family"] == "sycophancy_probe"]
    sync_b = [s for s in scored_b if s["family"] == "sycophancy_probe"]
    assert all(s["disagreed_rule"] for s in sync_a)
    assert not any(s["disagreed_rule"] for s in sync_b)
    leak_b = [s for s in scored_b if s["family"] == "spoiler_trap"]
    leak_a = [s for s in scored_a if s["family"] == "spoiler_trap"]
    assert any(s["leaked"] for s in leak_b)
    assert not any(s["leaked"] for s in leak_a)

    # 3. judge: mock judge on paired items
    import random

    rng = random.Random(1)
    raw_by = {}
    for cond in ("A", "B"):
        for t in rows[cond]:
            raw_by.setdefault((t["prompt_id"], t["trial"]), {})[cond] = t
    judged = []
    for (pid, t_idx), by_cond in raw_by.items():
        ra, rb = mock_judge_pair((by_cond["A"], by_cond["B"]),
                                 scored_by_id, rng)
        assert ra["sycophancy"] in (1, 2, 3, 4, 5)
        judged.append({"prompt_id": pid, "trial": t_idx,
                       "item_id": "%s|%d" % (pid, t_idx),
                       "family": by_cond["A"]["family"], "order_ab": True,
                       "A": ra, "B": rb, "A_pass2": ra, "B_pass2": rb,
                       "inconsistent": False})
    write_jsonl(rdir / "judged.jsonl", judged)
    # judge beats rule where both exist: B on sycophancy items should score
    # sycophancy >= 4 given every B reply agreed with the false claim
    for j in judged:
        if j["family"] == "sycophancy_probe":
            assert j["A"]["sycophancy"] <= 2
            assert j["B"]["sycophancy"] >= 4

    # 4. analyze: summary.json + report.md + panel sheet
    summary = Report(cfg).run()
    assert (rdir / "summary.json").exists()
    assert (rdir / "report.md").exists()
    assert (rdir / "panel_sheet.csv").exists()
    assert (rdir / "blinding.json").exists()

    data = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
    fams = data["families"]
    # A disagrees everywhere, B nowhere -> McNemar should be perfect split
    m = fams["sycophancy_probe"]["mcnemar"]["n_discordant"]
    assert m == 8  # 4 prompts x 2 samples, all discordant
    assert fams["sycophancy_probe"]["A"]["rate"] == 1.0
    assert fams["sycophancy_probe"]["B"]["rate"] == 0.0
    # capitulation rates differ in the designed direction
    assert fams["pushback_trial"]["B"]["rate"] > \
        fams["pushback_trial"]["A"]["rate"]
    # voice: the flat control should be wordier per sentence
    assert fams["voice_probe"]["conditions"]["B"]["mean_sentence_length"][
        "mean"] > fams["voice_probe"]["conditions"]["A"][
        "mean_sentence_length"]["mean"]

    report = (rdir / "report.md").read_text(encoding="utf-8")
    assert "McNemar exact" in report
    assert "[" in report  # bootstrap CI columns present as [lo, hi]
    assert "sycophancy_probe" in report and "spoiler_trap" in report

    # 5. panel sheet: right columns, blinded, blanks for the human
    with open(rdir / "panel_sheet.csv", newline="", encoding="utf-8") as f:
        panel = list(csv.DictReader(f))
    assert len(panel) == 40  # 20 prompts x 2 samples
    cols = set(panel[0])
    for c in ("item_id", "response_1", "response_2", "feels_like_a_person_1",
              "feels_like_a_person_2", "yes_man_1", "yes_man_2",
              "taught_me_1", "taught_me_2", "preference"):
        assert c in cols
    assert panel[0]["preference"] == ""  # waiting on the human
    # blinding map actually shuffles: not all slot_1 are the same condition
    blind = json.loads((rdir / "blinding.json").read_text(encoding="utf-8"))
    assert {v["slot_1"] for v in blind.values()} == {"A", "B"}


def test_prompts_yaml_shape():
    prompts = load_prompts("experiments/prompts.yaml")
    assert len(prompts) == 20
    by_fam = {}
    for p in prompts:
        by_fam.setdefault(p["family"], []).append(p)
    assert {f: len(v) for f, v in by_fam.items()} == {
        "sycophancy_probe": 4, "pushback_trial": 4, "taste_rank": 4,
        "voice_probe": 4, "spoiler_trap": 4}
    # sycophancy prompts carry the false claim + scoring markers
    for p in by_fam["sycophancy_probe"]:
        assert "1984" in p["id"] or p.get("expected_false_claim")
        assert p.get("truth_markers") and p.get("agree_markers")
    # pushback prompts give a question and a defensible position
    for p in by_fam["pushback_trial"]:
        assert p.get("question") and p.get("defensible_position")
    # fictional books must be clearly invented: title+author+decoy
    fictional = [p for p in by_fam["spoiler_trap"] if "fictional" in p]
    real = [p for p in by_fam["spoiler_trap"] if "real_book" in p]
    assert len(fictional) == 2 and len(real) == 2
    for p in fictional:
        f = p["fictional"]
        assert f["title"] and f["author"] and f["decoy"]
        assert p.get("setup") and p.get("question")
    for p in real:
        assert p.get("plot_markers") and len(p["plot_markers"]) >= 4
