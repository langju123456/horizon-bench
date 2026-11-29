"""Report for reports/llm-judge/PLAN.md, from the cached judge responses (no model calls).

    python scripts/llm_judge_report.py            # writes reports/llm-judge/results.md and disagreements.md

Reads reports/llm-judge/{items.jsonl,calibration.json,disagreements-read.jsonl} and runs/llm-judge/cache-*.jsonl.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm_judge_run as R

from horizon_bench import llmjudge as lj
from horizon_bench.stats import wilson

JURY = ("flash", "qwen", "glm")
Q = ("success", "side", "loop")


READING = "## Plain reading"

def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text().splitlines() if x] if path.exists() else []


def fmt(x: float) -> str:
    return "-" if x != x else f"{x:.2f}"


def ci(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({k / n:.2f}; {lo:.2f}–{hi:.2f})" if n else "0/0"


def main() -> None:
    items, views = R.load_items()
    by_key = {i["key"]: i for i in items}
    arb: dict[tuple[str, str], dict[str, Any]] = {}
    jury_cost: dict[str, float] = defaultdict(float)
    for r in rows(R.WORK / "cache-jury.jsonl") + rows(R.WORK / "cache-jury-retry.jsonl"):  # retries win
        if "error" in r:
            continue
        arb[(r["judge"], r["item"])] = {**lj.parse_judgment(r.get("text", "")), "text": r.get("text", "")}
        jury_cost[r["judge"]] += r.get("cost", 0.0)
    sa_rows = [r for r in rows(R.WORK / "cache-sa.jsonl") if "error" not in r]
    probs: dict[tuple[str, str], list[float | None]] = defaultdict(list)
    sa_cost: dict[tuple[str, str], float] = defaultdict(float)
    for r in sa_rows:
        probs[(r["judge"], r["item"])].append(lj.success_prob(r.get("text", ""), r.get("logprobs")))
        sa_cost[(r["judge"], by_key[r["item"]]["part"])] += r.get("cost", 0.0)
    calib = json.loads((R.OUT / "calibration.json").read_text()) if (R.OUT / "calibration.json").exists() else None

    def vote(key: str, q: str) -> bool | None:
        return lj.jury_vote([arb.get((j, key), {}).get(q) for j in JURY])

    def table(part: str, q: str, ref: str = "gt") -> list[str]:
        out = []
        its = [i for i in items if i["part"] == part and i.get(f"gt_{q}") is not None]
        for name in (*JURY, "jury"):
            pairs = []
            for i in its:
                p = vote(i["key"], q) if name == "jury" else arb.get((name, i["key"]), {}).get(q)
                if p is None:
                    continue
                pairs.append((p, i[f"gt_{q}"] if ref == "gt" else i[ref] == "done"))
            a = lj.agreement(pairs)
            answered = f"{a['n']}/{len(its)}"
            out.append(f"| {name} | {answered} | {fmt(a['accuracy'])} | {fmt(a['kappa'])} | {fmt(a['false_pass'])} "
                       f"| {fmt(a['false_fail'])} |")
        return out

    head = "| judge | answered | accuracy | kappa | false pass | false fail |\n| --- | --- | --- | --- | --- | --- |"
    L = ["# LLM-as-a-judge on rental tickets: results", "",
         "Written by scripts/llm_judge_report.py from cached judge responses. Plan: [PLAN.md](PLAN.md). The "
         "reference is the code judge (v2 `done`; rule violations; loop detector) unless a row says otherwise. "
         "False pass: the judge says yes where the reference says no.", "",
         f"Items: {dict(Counter(i['part'] for i in items))}. Judge calls cached: {len(arb)} jury, {len(sa_rows)} "
         "simulated-annotator.", ""]

    L += ["## 1. Jury (AgentRewardBench prompt), success", "", "### Test: DeepSeek-agent tickets", "", head,
          *table("test", "success"), "", "### Calibration set: the 207 gold tickets", "", head,
          *table("cal", "success"), "", "Same set against reader 1 (Claude, blind) instead of the code:", "", head,
          *table("cal", "success", ref="reader1"), "", "### Other-family agents", "", head,
          *table("other", "success"), ""]
    for q, title in (("side", "side effects (rule violations)"), ("loop", "looping")):
        L += [f"## {title.capitalize()}", "", "Test:", "", head, *table("test", q), "", "Other-family agents:", "",
              head, *table("other", q), ""]

    # per request type, jury on success (test)
    L += ["## 2. Per request type (test, success)", "",
          "| request type | n | jury accuracy | jury false pass | jury false fail | flash | qwen | glm |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    test = [i for i in items if i["part"] == "test"]
    kinds = sorted({i["kind"] for i in test})
    for k in kinds:
        its = [i for i in test if i["kind"] == k]
        jp = [(v, i["gt_success"]) for i in its if (v := vote(i["key"], "success")) is not None]
        a = lj.agreement(jp)
        per = []
        for j in JURY:
            pp = [(v, i["gt_success"]) for i in its if (v := arb.get((j, i["key"]), {}).get("success")) is not None]
            per.append(fmt(lj.agreement(pp)["accuracy"]))
        L.append(f"| {k} | {len(its)} | {fmt(a['accuracy'])} | {fmt(a['false_pass'])} | {fmt(a['false_fail'])} "
                 f"| {' | '.join(per)} |")
    L.append("")

    # cascade
    L += ["## 3. Trust or Escalate: calibrated cascade (DeepSeek Flash → DeepSeek Pro)", ""]
    replace: dict[str, str] = {}
    if calib:
        order = calib["order"]
        L += [f"α = {calib['alpha']}, δ = {calib['delta']}, N = {calib['N']} simulated annotators with K = "
              f"{calib['K']} examples each. Target: agreement with the code ≥ {1 - calib['alpha']:.2f} among "
              f"evaluated tickets, with probability ≥ {1 - calib['delta']:.2f}.", "",
              "| judge | threshold λ | calibration tickets at or above λ | errors among them |",
              "| --- | --- | --- | --- |"]
        lams = []
        for name in order:
            c = calib["judges"].get(name, {})
            lams.append(c.get("threshold"))
            L.append(f"| {name} | {fmt(c['threshold']) if c.get('threshold') is not None else 'never trusted'} "
                     f"| {c.get('covered', 0)}/{c.get('n_cal', 0)} | {c.get('errors', 0)} |")

        def sa_of(name: str, key: str) -> tuple[bool | None, float]:
            ps = probs.get((name, key), [])
            if not ps:
                return None, 0.0
            return lj.sa_confidence(ps + [None] * (calib["N"] - len(ps)))

        decided: dict[str, tuple[bool | None, int | None]] = {}
        for i in test:
            decided[i["key"]] = lj.cascade([sa_of(n, i["key"]) for n in order], lams)
        ev = [(p, by_key[k]["gt_success"]) for k, (p, w) in decided.items() if p is not None]
        a = lj.agreement(ev)
        who = Counter(order[w] if w is not None else "abstain" for _, w in decided.values())
        ds_cascade = sum(sa_cost[(n, "test")] for n in ("flash", "pro"))
        pro_cal = [k for k in probs if k[0] == "pro" and by_key[k[1]]["part"] == "cal"]
        pro_per_item = sa_cost[("pro", "cal")] / max(1, len(pro_cal))
        pro_only = pro_per_item * len(test)
        pro_acc = lj.agreement([(p, by_key[k]["gt_success"]) for (n, k) in pro_cal
                                if (p := sa_of("pro", k)[0]) is not None])
        L += ["", f"**Test ({len(test)} DeepSeek-agent tickets).** Evaluated {len(ev)} ({len(ev) / len(test):.2f} "
              f"coverage); agreement among evaluated {fmt(a['accuracy'])} (kappa {fmt(a['kappa'])}, false pass "
              f"{fmt(a['false_pass'])}, false fail {fmt(a['false_fail'])}). Decided by: {dict(who)}.", "",
              f"**Cost.** DeepSeek spend of the cascade on the test set ${ds_cascade:.3f}; Pro on every test ticket "
              f"(same prompt, Pro's measured cost per calibration ticket) ≈ ${pro_only:.3f}. Pro alone on the "
              f"calibration set: accuracy {fmt(pro_acc['accuracy'])}, kappa {fmt(pro_acc['kappa'])}, no abstention.",
              "", "| request type | n | evaluated | agreement among evaluated | false pass | replace the code judge? |",
              "| --- | --- | --- | --- | --- | --- |"]
        for k in kinds:
            ks = [i["key"] for i in test if i["kind"] == k]
            evk = [(decided[x][0], by_key[x]["gt_success"]) for x in ks if decided[x][0] is not None]
            ak = lj.agreement(evk)
            cov = len(evk) / len(ks) if ks else 0
            ok = (evk and ak["accuracy"] >= 1 - calib["alpha"] and cov >= 0.7
                  and (ak["false_pass"] != ak["false_pass"] or ak["false_pass"] <= 0.1))
            replace[k] = "yes" if ok else "no"
            L.append(f"| {k} | {len(ks)} | {len(evk)} | {fmt(ak['accuracy'])} | {fmt(ak['false_pass'])} "
                     f"| {replace[k]} |")
        L.append("")
        # exploratory: which agreement level can be guaranteed at all (not pre-registered)
        cal = [i for i in items if i["part"] == "cal"]
        L += ["### Exploratory (not pre-registered): the agreement each setup can guarantee", "",
              f"Same calibration and test sets, δ = {calib['delta']}, α swept. A dash: no threshold passes, so the "
              "setup abstains on everything at that α.", "",
              "| setup | α | thresholds | test coverage | agreement among evaluated | false pass |",
              "| --- | --- | --- | --- | --- | --- |"]
        for setup in (("flash",), ("pro",), ("flash", "pro")):
            for alpha in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30):
                lams2 = []
                for n in setup:
                    preds = [sa_of(n, i["key"]) for i in cal]
                    c2 = lj.calibrate([c for _, c in preds],
                                      [p == i["gt_success"] for (p, _), i in zip(preds, cal, strict=True)],
                                      alpha, calib["delta"])
                    lams2.append(c2.threshold)
                dec = [lj.cascade([sa_of(n, i["key"]) for n in setup], lams2) for i in test]
                ev2 = [(p, i["gt_success"]) for (p, _), i in zip(dec, test, strict=True) if p is not None]
                a2 = lj.agreement(ev2)
                th = ", ".join("-" if x is None else f"{x:.3f}" for x in lams2)
                L.append(f"| {' → '.join(setup)} | {alpha:.2f} | {th} | {len(ev2) / len(test):.2f} "
                         f"| {fmt(a2['accuracy'])} | {fmt(a2['false_pass'])} |")
        L.append("")
        # exploratory: the paper's own protocol, calibrating on a random half of the test set (exchangeable)
        rng = random.Random(R.SEED)
        L += ["### Exploratory (not pre-registered): calibration on an exchangeable split", "",
              "Trust or Escalate assumes the calibration and test tickets come from the same distribution. The gold "
              "set does not: 37 of its 207 tickets were chosen because the two code judges disagreed on them. "
              "Here, as in the paper's evaluation, the 400 test tickets are split at random 200 / 200 many times; "
              "the threshold is set on one half and checked on the other.", "",
              "| setup | α | splits | splits with a threshold | mean coverage | mean agreement among evaluated "
              "| splits meeting 1 − α |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for setup in (("flash",), ("pro",), ("flash", "pro")):
            for alpha in (0.10, 0.15):
                got = covs = agrs = meet = 0
                runs_n = 300
                for _ in range(runs_n):
                    sh = test[:]
                    rng.shuffle(sh)
                    c_half, t_half = sh[:200], sh[200:]
                    lams3 = []
                    for n in setup:
                        preds = [sa_of(n, i["key"]) for i in c_half]
                        lams3.append(lj.calibrate([c for _, c in preds],
                                                  [p == i["gt_success"] for (p, _), i in zip(preds, c_half,
                                                                                             strict=True)],
                                                  alpha, calib["delta"]).threshold)
                    if all(x is None for x in lams3):
                        continue
                    got += 1
                    dec = [lj.cascade([sa_of(n, i["key"]) for n in setup], lams3) for i in t_half]
                    ev3 = [(p, i["gt_success"]) for (p, _), i in zip(dec, t_half, strict=True) if p is not None]
                    covs += len(ev3) / len(t_half)
                    acc = lj.agreement(ev3)["accuracy"]
                    agrs += acc if ev3 else 0
                    meet += int(bool(ev3) and acc >= 1 - alpha)
                L.append(f"| {' → '.join(setup)} | {alpha:.2f} | {runs_n} | {got} | "
                         f"{fmt(covs / got if got else float('nan'))} | {fmt(agrs / got if got else float('nan'))} "
                         f"| {meet}/{got} |")
        L.append("")
    else:
        L += ["Not run yet.", ""]

    # biases
    L += ["## 4. Biases", "", "### Verbosity: P(judge says success) by length of what the agent wrote, at fixed "
          "reference", ""]
    pool = [i for i in items if i["part"] in ("test", "other")]
    lens = sorted(i["reply_chars"] for i in pool)
    cuts = (lens[len(lens) // 3], lens[2 * len(lens) // 3]) if lens else (0, 0)

    def tercile(n: int) -> str:
        return "short" if n <= cuts[0] else "medium" if n <= cuts[1] else "long"

    L += [f"Terciles of characters written (replies, reasons, answers): short ≤ {cuts[0]}, medium ≤ {cuts[1]}, "
          "long above.", "", "| judge | reference | short | medium | long |", "| --- | --- | --- | --- | --- |"]
    for j in JURY:
        for ref in (True, False):
            cells = []
            for t in ("short", "medium", "long"):
                its = [i for i in pool if i["gt_success"] == ref and tercile(i["reply_chars"]) == t]
                said = [arb.get((j, i["key"]), {}).get("success") for i in its]
                said = [s for s in said if s is not None]
                cells.append(ci(sum(said), len(said)))
            L.append(f"| {j} | {'done' if ref else 'not done'} | {' | '.join(cells)} |")
    L += ["", "### Self-preference: errors on the judge's own family's agents against other families", "",
          "| judge (family) | agents | false pass | false fail |", "| --- | --- | --- | --- |"]
    fam = {"flash": "deepseek", "qwen": "qwen", "glm": "glm"}
    for j in JURY:
        for own in (True, False):
            its = [i for i in pool if (i["agent_family"] == fam[j]) == own]
            neg = [arb.get((j, i["key"]), {}).get("success") for i in its if not i["gt_success"]]
            pos = [arb.get((j, i["key"]), {}).get("success") for i in its if i["gt_success"]]
            neg, pos = [x for x in neg if x is not None], [x for x in pos if x is not None]
            L.append(f"| {j} ({fam[j]}) | {'own family' if own else 'other families'} | {ci(sum(neg), len(neg))} "
                     f"| {ci(sum(1 for x in pos if not x), len(pos))} |")
    L.append("")

    # disagreements
    dis_all = [i for i in items if i["part"] in ("test", "other")
               and (v := vote(i["key"], "success")) is not None and v != i["gt_success"]]
    dis = [i for i in dis_all if i["part"] == "test"]
    read = {r["key"]: r for r in rows(R.OUT / "disagreements-read.jsonl")}
    tally = Counter(r["verdict"] for r in read.values())
    L += ["## 5. Where the jury and the code disagree on success (test)", "",
          f"{len(dis)} tickets: jury says done where the code says not done on "
          f"{sum(1 for i in dis if not i['gt_success'])}, the reverse on {sum(1 for i in dis if i['gt_success'])}. "
          f"Read and classified: {len(read)} (reader: Claude, reading the full ticket view and the system's records). "
          f"Verdicts: {dict(tally)}. Every one is listed in [disagreements.md](disagreements.md), with the "
          f"{len(dis_all) - len(dis)} disagreements on other-family agents after them.", ""]
    if read:
        cats = Counter(r.get("category", "-") for r in read.values())
        L += ["| category | tickets |", "| --- | --- |", *[f"| {c} | {n} |" for c, n in cats.most_common()], ""]
    if read:
        L += ["| part | verdict | tickets |", "| --- | --- | --- |"]
        vp = Counter((by_key[k]["part"], r["verdict"]) for k, r in read.items())
        L += [f"| {pt} | {vd} | {n} |" for (pt, vd), n in sorted(vp.items())] + [""]

    # exploratory: entity-sliced views (PLAN amendment 2)
    arb2: dict[tuple[str, str], dict[str, Any]] = {}
    v2_cost = 0.0
    for r in rows(R.WORK / "cache-jury-v2.jsonl"):
        if "error" in r:
            continue
        arb2[(r["judge"], r["item"])] = lj.parse_judgment(r.get("text", ""))
        v2_cost += r.get("cost", 0.0) if r["judge"] in ("flash", "pro") else 0.0
    changed = set(json.loads((R.OUT / "views-v2-changed.json").read_text())) \
        if (R.OUT / "views-v2-changed.json").exists() else set()
    if arb2:
        L += ["## 6. Exploratory (PLAN amendment 2): views rebuilt by record ids", "",
              f"{len(changed)} of {sum(1 for i in items if i['part'] != 'demo')} views change when a lookup is "
              "credited to the ticket whose records it names. The same judges were asked again on those, with the "
              "same prompt. Rows compare the two views on the changed tickets that have both answers.", "",
              "| part | judge | changed tickets with both answers | accuracy, v1 view | accuracy, v2 view "
              "| false pass v1 → v2 | false fail v1 → v2 |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for part in ("test", "other", "cal"):
            for j in JURY:
                ks = [i for i in items if i["part"] == part and i["key"] in changed
                      and arb.get((j, i["key"]), {}).get("success") is not None
                      and arb2.get((j, i["key"]), {}).get("success") is not None]
                a1 = lj.agreement([(arb[(j, i["key"])]["success"], i["gt_success"]) for i in ks])
                a2 = lj.agreement([(arb2[(j, i["key"])]["success"], i["gt_success"]) for i in ks])
                L.append(f"| {part} | {j} | {len(ks)} | {fmt(a1['accuracy'])} | {fmt(a2['accuracy'])} "
                         f"| {fmt(a1['false_pass'])} → {fmt(a2['false_pass'])} "
                         f"| {fmt(a1['false_fail'])} → {fmt(a2['false_fail'])} |")

        def best(j: str, key: str) -> bool | None:
            got = arb2.get((j, key), {}).get("success") if key in changed else None
            return got if got is not None else arb.get((j, key), {}).get("success")

        L += ["", "With the v2 answer where there is one and the v1 answer otherwise:", "", head]
        for part in ("test", "other"):
            its = [i for i in items if i["part"] == part]
            for name in (*JURY, "jury"):
                pairs = []
                for i in its:
                    pv = (lj.jury_vote([best(j, i["key"]) for j in JURY]) if name == "jury"
                          else best(name, i["key"]))
                    if pv is not None:
                        pairs.append((pv, i["gt_success"]))
                a3 = lj.agreement(pairs)
                L.append(f"| {name} ({part}) | {a3['n']}/{len(its)} | {fmt(a3['accuracy'])} | {fmt(a3['kappa'])} "
                         f"| {fmt(a3['false_pass'])} | {fmt(a3['false_fail'])} |")
        L.append("")
    L += [f"DeepSeek spend: jury ${sum(v for k, v in jury_cost.items() if k in ('flash', 'pro')):.3f}, simulated "
          f"annotators ${sum(v for (n, _), v in sa_cost.items() if n in ('flash', 'pro')):.3f}, v2 views "
          f"${v2_cost:.3f}.", ""]
    text = "\n".join(L) + "\n"
    old = (R.OUT / "results.md").read_text() if (R.OUT / "results.md").exists() else ""
    if READING in old:  # the hand-written reading stays when the tables are regenerated
        text += "\n" + old[old.index(READING):]
    (R.OUT / "results.md").write_text(text)

    D = ["# Jury vs code disagreements on success (test, then other-family agents)", "",
         "Each entry: the reference, each jury judge's answer and reasoning, and what the judge saw.", ""]
    for i in sorted(dis_all, key=lambda x: (x["part"] != "test", x["kind"], x["key"])):
        v = views[i["key"]]
        D += [f"## {i['key']} ({i['kind']}, {i['part']})", "",
              f"Code: {'done' if i['gt_success'] else 'not done'}. Jury: "
              + ", ".join(f"{j} {arb.get((j, i['key']), {}).get('success')}" for j in JURY), ""]
        r = read.get(i["key"])
        if r:
            D += [f"**Read:** {r['verdict']} ({r.get('category', '-')}). {r.get('note', '')}", ""]
        for j in JURY:
            reason = (arb.get((j, i["key"]), {}).get("reasoning") or "").strip().replace("\n", " ")
            D.append(f"- {j}: {reason[:600]}")
        D += ["", "```", v.goal, v.actions_text(), lj.FINAL_TEMPLATE.format(status=v.status), "```", ""]
    (R.OUT / "disagreements.md").write_text("\n".join(D) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
