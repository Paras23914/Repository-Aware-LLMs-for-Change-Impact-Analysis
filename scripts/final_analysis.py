"""Final-report analysis from saved run artifacts (no model calls).

Usage:
    python scripts/final_analysis.py \
        --repeat r1=runs/m3_ivy1028,runs/m3_r1,runs/m3_compress \
        --repeat r2=runs/m4_repeat2 \
        --out-dir results/final

Each --repeat is a name and a comma-separated list of run folders that together hold one
complete pass over the tasks (one run per task and condition). Pass the repeats in order.

Writes to --out-dir:
  runs_long.csv       one row per (repeat, task, condition)
  summary.md          every table used in the report
  numbers.tex         \\newcommand values that the paper includes, so text and tables match
  fig_f1.pdf          F1 by condition (task means, with baselines)
  fig_cost.pdf        input tokens and latency by condition
  fig_repeat.pdf      per-cell F1 across repeats
  missed_paths.csv    one row per gold path with its category and hit counts
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

from rescore_lenient import score_run as lenient_score_run  # same folder; no model calls

CONDITIONS = ["C0_CAND", "C1_CAND", "C2_CAND", "C3_CAND"]
SHORT = {"C0_CAND": "C0", "C1_CAND": "C1", "C2_CAND": "C2", "C3_CAND": "C3"}
SEED = 42
CHANGELOG = re.compile(r"(^|/)(changes?|changelog|release[-_ ]?notes?|news)(\.[a-z]+)?$", re.I)


def load_repeat(dirs):
    runs, candidates = {}, {}
    for folder in dirs:
        for path in sorted(Path(folder).rglob("*_pilot.json")):
            art = json.loads(path.read_text(encoding="utf-8"))
            cond = art["predictor_input_policy"]["condition"]
            if cond not in CONDITIONS:
                continue
            key = (art["task"]["task_id"], cond)
            if key in runs:
                raise SystemExit(f"duplicate run for {key} in {folder}")
            runs[key] = art
            if cond == "C0_CAND":
                ctx = json.loads(Path(str(path).replace("_pilot.json", "_context.json")).read_text(encoding="utf-8"))
                candidates[key[0]] = {i["path"] for i in ctx["items"] if i["kind"] == "candidate_path"}
    return runs, candidates


def ranked(art):
    run = art["model_run"]
    preds = [p["path"] for p in run.get("predictions") or []]
    if preds:
        return preds
    diag = run.get("path_diagnostics") or {}
    return [e["path"] for e in diag.get("paths", [])]


def category(path):
    if CHANGELOG.search(path):
        return "change log"
    low = path.lower()
    if "/test/" in low or "/tests/" in low or re.search(r"test(case)?\.java$", low) or low.startswith("src/test"):
        return "test file"
    if low.endswith(".java"):
        return "production Java"
    return "other non-Java"


DIGITS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]


def tex_name(key):
    """LaTeX macro names cannot hold digits: spell them out (C0 -> CZero)."""
    return re.sub(r"\d", lambda m: DIGITS[int(m.group())], key)



MARKS = {}


def md_tables(lines):
    """Split markdown lines into tables: lists of rows (lists of cell strings)."""
    tables, cur = [], []
    for line in lines + [""]:
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    return tables


def tex_cell(c):
    return (c.replace("%", "\\%").replace("±", "$\\pm$").replace("Δ", "$\\Delta$").replace("≥", "$\\geq$")
             .replace("→", "$\\to$").replace("_", "\\_").replace("&", "\\&"))


def tex_table(rows, align=None):
    ncol = len(rows[0])
    align = align or "l" + "r" * (ncol - 1)
    out = ["\\begin{tabular}{" + align + "}", "\\toprule", " & ".join(tex_cell(c) for c in rows[0]) + " \\\\", "\\midrule"]
    out += [" & ".join(tex_cell(c) for c in r) + " \\\\" for r in rows[1:]]
    out += ["\\bottomrule", "\\end{tabular}"]
    return "\n".join(out) + "\n"



def mean(xs):
    xs = list(xs)
    return statistics.fmean(xs) if xs else float("nan")


def sd(xs):
    xs = list(xs)
    return statistics.stdev(xs) if len(xs) > 1 else float("nan")


def fmt(x, nd=3):
    return "n/a" if x != x else f"{x:.{nd}f}"


def boot_ci(diffs, n=10000):
    rng = np.random.default_rng(SEED)
    arr = np.asarray(diffs, float)
    if len(arr) < 2:
        return (float("nan"), float("nan"))
    means = rng.choice(arr, (n, len(arr)), replace=True).mean(axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", action="append", required=True, help="name=dir1,dir2")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    repeats = []
    for spec in args.repeat:
        name, dirs = spec.split("=", 1)
        runs, cands = load_repeat(dirs.split(","))
        repeats.append((name, runs, cands))
    names = [r[0] for r in repeats]
    cands = {}
    for _, _, c in repeats:
        cands.update(c)
    tasks = sorted({k[0] for _, runs, _ in repeats for k in runs})
    gold = {}
    for _, runs, _ in repeats:
        for (t, _c), art in runs.items():
            gold[t] = list(art["task"]["changed_paths_reference"])

    # ---------- long table ----------
    rows = []
    for name, runs, _ in repeats:
        for t in tasks:
            for c in CONDITIONS:
                art = runs.get((t, c))
                if art is None:
                    continue
                run = art["model_run"]
                ok = run["status"] == "ok"
                m = art.get("model_metrics") or {}
                rows.append({
                    "repeat": name, "task_id": t, "condition": c, "status": run["status"], "valid": ok,
                    "f1": m.get("f1") if ok else "", "precision": m.get("precision") if ok else "",
                    "recall": m.get("recall") if ok else "", "recall_at_5": m.get("recall_at_5") if ok else "",
                    "recall_at_10": m.get("recall_at_10") if ok else "",
                    "input_tokens": run.get("input_tokens"), "output_tokens": run.get("output_tokens"),
                    "latency_s": round(float(run["latency_ms"]) / 1000, 2) if run.get("latency_ms") else "",
                    "ranked_top10": ";".join(ranked(art)[:10]),
                })
    with (out / "runs_long.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    cell = {(r["repeat"], r["task_id"], r["condition"]): r for r in rows}
    L = ["# Final analysis (from saved artifacts)", "",
         f"Repeats: {', '.join(names)}. Tasks: {len(tasks)}. Runs: {len(rows)}.", ""]
    N = {}

    # ---------- T1: per repeat strict ----------
    MARKS["t1"] = len(L)
    L += ["## Table 1. Strict mean F1 per repeat (valid runs only) and validity", "",
          "| Condition | " + " | ".join(f"{n} F1 (valid/total)" for n in names) + " | Mean of repeats | SD of repeats |",
          "|---|" + "---|" * (len(names) + 2)]
    per_repeat_f1 = {c: [] for c in CONDITIONS}
    for c in CONDITIONS:
        cells = []
        for n in names:
            sel = [cell[(n, t, c)] for t in tasks if (n, t, c) in cell]
            v = [float(r["f1"]) for r in sel if r["valid"]]
            per_repeat_f1[c].append(mean(v))
            cells.append(f"{fmt(mean(v))} ({len(v)}/{len(sel)})")
            N[f"valid{SHORT[c]}{n}"] = len(v)
            N[f"total{SHORT[c]}{n}"] = len(sel)
        L.append(f"| {SHORT[c]} | " + " | ".join(cells) + f" | {fmt(mean(per_repeat_f1[c]))} | {fmt(sd(per_repeat_f1[c]))} |")
    L.append("")

    MARKS["t1"] = (MARKS["t1"], len(L))
    # ---------- T2: task-level means, strict and all-tasks (invalid = 0) ----------
    task_f1_strict = {c: {} for c in CONDITIONS}
    task_f1_zero = {c: {} for c in CONDITIONS}
    for c in CONDITIONS:
        for t in tasks:
            sel = [cell[(n, t, c)] for n in names if (n, t, c) in cell]
            valid = [float(r["f1"]) for r in sel if r["valid"]]
            if valid:
                task_f1_strict[c][t] = mean(valid)
            if sel:
                task_f1_zero[c][t] = mean(float(r["f1"]) if r["valid"] else 0.0 for r in sel)
    MARKS["t2"] = len(L)
    L += ["## Table 2. Task-level F1 (repeats averaged within task)", "",
          "Strict: tasks with at least one valid run, valid runs only. All-tasks: every task, rejected runs scored 0.", "",
          "| Condition | Strict tasks | Strict mean F1 ± SD | All tasks | All-tasks mean F1 ± SD |", "|---|---|---|---|---|"]
    for c in CONDITIONS:
        s, z = list(task_f1_strict[c].values()), list(task_f1_zero[c].values())
        L.append(f"| {SHORT[c]} | {len(s)} | {fmt(mean(s))} ± {fmt(sd(s))} | {len(z)} | {fmt(mean(z))} ± {fmt(sd(z))} |")
        N[f"strictF{SHORT[c]}"] = fmt(mean(s))
        N[f"zeroF{SHORT[c]}"] = fmt(mean(z))
        N[f"zeroSD{SHORT[c]}"] = fmt(sd(z))
        N[f"strictN{SHORT[c]}"] = len(s)
    L.append("")

    MARKS["t2"] = (MARKS["t2"], len(L))
    # ---------- T3: paired tests on all-tasks (invalid = 0) ----------
    MARKS["t3"] = len(L)
    L += ["## Table 3. Paired comparison against C0 (all tasks, rejected = 0)", "",
          "Wilcoxon signed-rank (two-sided, zero differences dropped); dz = mean difference / SD of differences; "
          "95% CI by bootstrap (10,000 resamples, seed 42). Exploratory, no multiplicity correction.", "",
          "| Comparison | n | Mean ΔF1 | 95% CI | dz | p | better/tie/worse |", "|---|---|---|---|---|---|---|"]
    for c in CONDITIONS[1:]:
        common = [t for t in tasks if t in task_f1_zero[c] and t in task_f1_zero["C0_CAND"]]
        d = np.array([task_f1_zero[c][t] - task_f1_zero["C0_CAND"][t] for t in common])
        lo, hi = boot_ci(d)
        dz = d.mean() / d.std(ddof=1) if len(d) > 1 and d.std(ddof=1) > 0 else float("nan")
        nz = d[d != 0]
        p = stats.wilcoxon(nz).pvalue if len(nz) >= 1 else float("nan")
        L.append(f"| {SHORT[c]} vs C0 | {len(d)} | {d.mean():+.3f} | [{lo:+.3f}, {hi:+.3f}] | {fmt(dz, 2)} | {fmt(p)} | "
                 f"{int((d > 0).sum())} / {int((d == 0).sum())} / {int((d < 0).sum())} |")
        N[f"dMean{SHORT[c]}"] = f"{d.mean():+.3f}"
        N[f"dLo{SHORT[c]}"] = f"{lo:+.3f}"
        N[f"dHi{SHORT[c]}"] = f"{hi:+.3f}"
        N[f"dP{SHORT[c]}"] = fmt(p)
        N[f"dDz{SHORT[c]}"] = fmt(dz, 2)
    mat = [[task_f1_zero[c][t] for c in CONDITIONS] for t in tasks if all(t in task_f1_zero[c] for c in CONDITIONS)]
    if len(mat) > 2:
        fr = stats.friedmanchisquare(*np.array(mat).T)
        L += ["", f"Friedman test across C0-C3 on {len(mat)} tasks: chi2 = {fr.statistic:.2f}, p = {fr.pvalue:.3f}.", ""]
        N["friedmanN"] = len(mat)
        N["friedmanP"] = fmt(fr.pvalue)
    # paired set: valid in all four conditions in all repeats
    paired = [t for t in tasks if all((n, t, c) in cell and cell[(n, t, c)]["valid"] for n in names for c in CONDITIONS)]
    L += ["", f"Tasks valid in all four conditions in every repeat: {len(paired)} ({', '.join(paired) or 'none'}).", ""]
    N["pairedN"] = len(paired)
    if paired:
        L += ["| Condition | Mean F1 on paired tasks |", "|---|---|"]
        for c in CONDITIONS:
            v = mean(float(cell[(n, t, c)]["f1"]) for n in names for t in paired)
            L.append(f"| {SHORT[c]} | {fmt(v)} |")
            N[f"pairedF{SHORT[c]}"] = fmt(v)
        L.append("")

    MARKS["t3"] = (MARKS["t3"], len(L))
    # ---------- T4: cost ----------
    MARKS["t4"] = len(L)
    L += ["## Table 4. Cost per run (mean over all runs, repeats pooled)", "",
          "| Condition | Input tokens | Output tokens | Latency (s) | Input ratio to C0 |", "|---|---|---|---|---|"]
    base_in = None
    for c in CONDITIONS:
        sel = [r for r in rows if r["condition"] == c and r["input_tokens"] not in (None, "")]
        it = mean(float(r["input_tokens"]) for r in sel)
        ot = mean(float(r["output_tokens"]) for r in sel)
        lat = mean(float(r["latency_s"]) for r in sel if r["latency_s"] != "")
        base_in = base_in or it
        L.append(f"| {SHORT[c]} | {it:,.0f} | {ot:,.0f} | {lat:.1f} | {it / base_in:.1f}x |")
        N[f"in{SHORT[c]}"] = f"{it:,.0f}"
        N[f"lat{SHORT[c]}"] = f"{lat:.1f}"
        N[f"ratio{SHORT[c]}"] = f"{it / base_in:.1f}"
    L.append("")

    MARKS["t4"] = (MARKS["t4"], len(L))
    # ---------- T5: baselines (read from each task's first available artifact) ----------
    L += ["## Table 5. Model-free baselines (from each task's first available artifact)", "",
          "| Baseline | Tasks | Mean F1 ± SD |", "|---|---|---|"]
    base = {"dependency": [], "historical_cochange": []}
    for t in tasks:
        # baselines are deterministic: take the first repeat that has this task
        art = next((r[1][(t, "C0_CAND")] for r in repeats if (t, "C0_CAND") in r[1]), None)
        if art:
            for b in base:
                base[b].append(art["baselines"][b]["metrics"]["f1"])
    for b, v in base.items():
        L.append(f"| {b} | {len(v)} | {fmt(mean(v))} ± {fmt(sd(v))} |")
    N["baseDep"] = fmt(mean(base["dependency"]))
    N["baseCo"] = fmt(mean(base["historical_cochange"]))
    L.append("")

    # ---------- T6: repeat spread ----------
    MARKS["t6"] = len(L)
    L += ["## Table 6. Run-to-run variation (same prompts, model and settings)", "",
          "| Cond. | Pairs | Identical | Top-10 Jaccard | Same status | Mean abs ΔF1 | Max abs ΔF1 |",
          "|---|---|---|---|---|---|---|"]
    tot_pairs = tot_ident = 0
    allabs = []
    for c in CONDITIONS:
        pairs = ident = same = 0
        jac, absd = [], []
        for t in tasks:
            for a, b in itertools.combinations(names, 2):
                ra, rb = cell.get((a, t, c)), cell.get((b, t, c))
                if not ra or not rb:
                    continue
                pairs += 1
                la, lb = ranked(repeats[names.index(a)][1][(t, c)]), ranked(repeats[names.index(b)][1][(t, c)])
                ident += la == lb
                ua, ub = set(la[:10]), set(lb[:10])
                jac.append(len(ua & ub) / len(ua | ub) if ua | ub else 1.0)
                same += ra["valid"] == rb["valid"]
                if ra["valid"] and rb["valid"]:
                    absd.append(abs(float(ra["f1"]) - float(rb["f1"])))
        tot_pairs += pairs
        tot_ident += ident
        allabs += absd
        L.append(f"| {SHORT[c]} | {pairs} | {ident} | {fmt(mean(jac))} | {same}/{pairs} | {fmt(mean(absd))} | {fmt(max(absd) if absd else float('nan'))} |")
        N[f"ident{SHORT[c]}"] = ident
        N[f"pairs{SHORT[c]}"] = pairs
    L += ["", f"All conditions: {tot_ident}/{tot_pairs} identical ranked lists; mean abs ΔF1 {fmt(mean(allabs))}, max {fmt(max(allabs) if allabs else float('nan'))} over {len(allabs)} pairs valid in both.", ""]
    N["identAll"] = tot_ident
    N["pairsAll"] = tot_pairs
    N["absDeltaMean"] = fmt(mean(allabs))
    N["absDeltaMax"] = fmt(max(allabs) if allabs else float("nan"))
    # SD of F1 across repeats for each cell valid in every repeat
    cell_sd = []
    for t in tasks:
        for c in CONDITIONS:
            vals = [cell[(n, t, c)] for n in names if (n, t, c) in cell]
            if len(vals) == len(names) and all(v["valid"] for v in vals):
                cell_sd.append(sd(float(v["f1"]) for v in vals))
    N["cellSDmean"] = fmt(mean(cell_sd))
    L += [f"Mean within-cell SD of F1 over repeats (cells valid in every repeat, n = {len(cell_sd)}): {fmt(mean(cell_sd))}.", ""]

    MARKS["t6"] = (MARKS["t6"], len(L))
    # ---------- T7: invalid runs ----------
    MARKS["t7"] = len(L)
    L += ["## Table 7. Rejected runs (all repeats)", "", "| Condition | Rejected / total | Missing at parent | Duplicate path | Other |", "|---|---|---|---|---|"]
    for c in CONDITIONS:
        bad = tot = miss = dup = oth = 0
        for n, runs, _ in repeats:
            for (t, cc), art in runs.items():
                if cc != c:
                    continue
                tot += 1
                run = art["model_run"]
                if run["status"] != "ok":
                    bad += 1
                    err = str(run.get("error") or "").lower()
                    if "not exist" in err or "parent" in err or "missing" in err:
                        miss += 1
                    elif "duplicate" in err or "repeat" in err:
                        dup += 1
                    else:
                        oth += 1
        L.append(f"| {SHORT[c]} | {bad} / {tot} | {miss} | {dup} | {oth} |")
        N[f"rej{SHORT[c]}"] = bad
        N[f"rejTotal{SHORT[c]}"] = tot
    L.append("")

    MARKS["t7"] = (MARKS["t7"], len(L))
    # ---------- T8: missed paths by category ----------
    MARKS["t8"] = len(L)
    L += ["## Table 8. Gold paths by category: offered in candidate list, and hit in top-10 (valid runs, repeats pooled)", "",
          "| Kind of path | Gold | Offered | Hit (any) | Hit (C0) | Hit (C3) |", "|---|---|---|---|---|---|"]
    mp = []
    agg = defaultdict(lambda: [0, 0, 0, 0, 0])
    for t in tasks:
        for g in gold[t]:
            cat = category(g)
            offered = g in cands.get(t, set())
            hits = {c: 0 for c in CONDITIONS}
            valid_n = {c: 0 for c in CONDITIONS}
            for n, runs, _ in repeats:
                for c in CONDITIONS:
                    art = runs.get((t, c))
                    if art and art["model_run"]["status"] == "ok":
                        valid_n[c] += 1
                        hits[c] += g in ranked(art)[:10]
            any_hit = any(hits.values())
            mp.append({"task_id": t, "path": g, "category": cat, "in_candidates": offered, "hit_any": any_hit,
                       **{f"hits_{SHORT[c]}": f"{hits[c]}/{valid_n[c]}" for c in CONDITIONS}})
            a = agg[cat]
            a[0] += 1
            a[1] += offered
            a[2] += any_hit
            a[3] += hits["C0_CAND"] > 0
            a[4] += hits["C3_CAND"] > 0
    for cat in ["production Java", "test file", "change log", "other non-Java"]:
        a = agg[cat]
        L.append(f"| {cat} | {a[0]} | {a[1]} | {a[2]} | {a[3]} | {a[4]} |")
        key = cat.split()[0] if cat != "production Java" else "prod"
        N[f"cat{key.capitalize()}Gold"] = a[0]
        N[f"cat{key.capitalize()}Off"] = a[1]
        N[f"cat{key.capitalize()}Hit"] = a[2]
    tg = sum(len(v) for v in gold.values())
    to = sum(1 for r in mp if r["in_candidates"])
    th = sum(1 for r in mp if r["hit_any"])
    L += ["", f"Total gold paths {tg}; offered {to} ({to / tg:.3f}); hit by any run {th} ({th / tg:.3f}); "
          f"hit among offered {sum(1 for r in mp if r['in_candidates'] and r['hit_any'])}/{to}.", ""]
    MARKS["t8"] = (MARKS["t8"], len(L))
    N["goldTotal"] = tg
    N["goldOffered"] = to
    N["goldCoverage"] = f"{to / tg:.3f}"
    N["goldHit"] = th
    N["nTasks"] = len(tasks)
    N["nRepeats"] = len(names)
    N["nRuns"] = len(rows)
    with (out / "missed_paths.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mp[0]))
        w.writeheader()
        w.writerows(mp)


    # ---------- T9: by repository ----------
    MARKS["t9"] = len(L)
    L += ["## Table 9. All-tasks F1 by repository (repeats averaged within task; rejected = 0)", "",
          "| Repository | Tasks | C0 | C1 | C2 | C3 |", "|---|---|---|---|---|---|"]
    for repo_key, label in [("ant-ivy", "Ivy"), ("commons-compress", "Compress")]:
        ts = [t for t in tasks if repo_key in t]
        cells = []
        for c in CONDITIONS:
            v = [task_f1_zero[c][t] for t in ts if t in task_f1_zero[c]]
            cells.append(f"{fmt(mean(v))} ± {fmt(sd(v))}" if len(v) > 1 else fmt(mean(v)))
        L.append(f"| {label} | {len(ts)} | " + " | ".join(cells) + " |")
    L.append("")
    MARKS["t9"] = (MARKS["t9"], len(L))

    # ---------- T10: per-task F1 ----------
    MARKS["t10"] = len(L)
    L += ["## Table 10. Per-task F1 (valid repeats averaged; k/n = valid repeats if some were rejected; rej. = all rejected)", "",
          "| Task | Gold | C0 | C1 | C2 | C3 |", "|---|---|---|---|---|---|"]
    for t in tasks:
        cells = []
        for c in CONDITIONS:
            vals = [cell[(n, t, c)] for n in names if (n, t, c) in cell]
            ok = [float(v["f1"]) for v in vals if v["valid"]]
            if not ok:
                cells.append("rej.")
            elif len(ok) < len(vals):
                cells.append(f"{mean(ok):.2f} ({len(ok)}/{len(vals)})")
            else:
                cells.append(f"{mean(ok):.2f}")
        L.append(f"| {t.replace('ripple-ant-ivy-', '').replace('ripple-commons-compress-', '')} | {len(gold[t])} | " + " | ".join(cells) + " |")
    L.append("")
    MARKS["t10"] = (MARKS["t10"], len(L))

    # ---------- T11: task list ----------
    MARKS["t11"] = len(L)
    L += ["## Table 11. Tasks: changed paths, Java files, change-log label, candidate coverage", "",
          "| Task | Paths | Java | Change log | Offered |", "|---|---|---|---|---|"]
    for t in tasks:
        g = gold[t]
        off = sum(1 for x in g if x in cands.get(t, set()))
        L.append(f"| {t.replace('ripple-ant-ivy-', '').replace('ripple-commons-compress-', '')} | {len(g)} | "
                 f"{sum(1 for x in g if x.endswith('.java'))} | {'yes' if any(category(x) == 'change log' for x in g) else 'no'} | {off}/{len(g)} |")
    L.append("")
    MARKS["t11"] = (MARKS["t11"], len(L))
    N["tasksChangeLog"] = sum(1 for t in tasks if any(category(x) == "change log" for x in gold[t]))
    N["tasksIvy"] = sum(1 for t in tasks if "ant-ivy" in t)
    N["tasksCompress"] = sum(1 for t in tasks if "commons-compress" in t)


    # ---------- T12: seed anchoring (observational) ----------
    MARKS["t12"] = len(L)
    seed_of, seed_in_gold = {}, {}
    for t in tasks:
        for _, runs, _ in repeats:
            art = runs.get((t, "C0_CAND"))
            if art:
                seed_of[t] = art["baselines"]["seed_path"]
                seed_in_gold[t] = seed_of[t] in gold[t]
                break
    wrong = [t for t in tasks if t in seed_of and not seed_in_gold[t]]
    L += ["## Table 12. Seed anchoring on tasks whose seed file is NOT a changed file", "",
          f"The seed file is the top lexical match to the issue; C1-C3 show its source. It is a changed file in "
          f"{sum(seed_in_gold.values())} of {len(seed_of)} tasks. Rates use every run, including rejected ones (raw paths).", "",
          "| Condition | Runs | Seed at rank 1 | Seed in top 3 |", "|---|---|---|---|"]
    for c in CONDITIONS:
        tot = top1 = top3 = 0
        for _, runs, _ in repeats:
            for t in wrong:
                art = runs.get((t, c))
                if not art:
                    continue
                pr = ranked(art)
                tot += 1
                top1 += bool(pr) and pr[0] == seed_of[t]
                top3 += seed_of[t] in pr[:3]
        L.append(f"| {SHORT[c]} | {tot} | {top1} ({top1 / tot:.0%}) | {top3} ({top3 / tot:.0%}) |" if tot else f"| {SHORT[c]} | 0 | n/a | n/a |")
        N[f"seedTop{SHORT[c]}"] = f"{top1}"
        N[f"seedTopPct{SHORT[c]}"] = f"{100 * top1 / tot:.0f}" if tot else "n/a"
        N[f"seedThree{SHORT[c]}"] = f"{top3}"
        N[f"seedRuns{SHORT[c]}"] = f"{tot}"
    L.append("")
    MARKS["t12"] = (MARKS["t12"], len(L))
    N["seedGoldTasks"] = sum(seed_in_gold.values())
    N["seedTasks"] = len(seed_of)
    N["seedWrongTasks"] = len(wrong)


    # ---------- T13: lenient re-score ----------
    MARKS["t13"] = len(L)
    L += ["## Table 13. Strict-all-tasks versus lenient scoring (task-level F1, repeats averaged)", "",
          "Lenient: a rejected run is scored on its valid, first-occurrence paths only (no new model calls); a rejected run without usable paths scores 0.", "",
          "| Condition | Strict (rejected = 0) | Lenient | Mean paths dropped in rejected runs |", "|---|---|---|---|"]
    lenient_task = {c: {} for c in CONDITIONS}
    dropped_all = {c: [] for c in CONDITIONS}
    for c in CONDITIONS:
        for t in tasks:
            vals = []
            for _, runs, _ in repeats:
                art = runs.get((t, c))
                if not art:
                    continue
                row = lenient_score_run(art)
                vals.append(float(row["f1"]) if row else 0.0)
                if row and row["lenient_applied"]:
                    dropped_all[c].append(row["dropped"])
            if vals:
                lenient_task[c][t] = mean(vals)
        z, ln = list(task_f1_zero[c].values()), list(lenient_task[c].values())
        L.append(f"| {SHORT[c]} | {fmt(mean(z))} | {fmt(mean(ln))} | {fmt(mean(dropped_all[c]), 1)} |")
        N[f"lenF{SHORT[c]}"] = fmt(mean(ln))
    L.append("")
    MARKS["t13"] = (MARKS["t13"], len(L))
    order_strict = sorted(CONDITIONS, key=lambda c: -mean(task_f1_zero[c].values()))
    order_len = sorted(CONDITIONS, key=lambda c: -mean(lenient_task[c].values()))
    N["lenSameOrder"] = "the same" if order_strict == order_len else "a different"
    N["lenOrder"] = " > ".join(SHORT[c] for c in order_len)


    # ---------- T14: rank of the first changed file (MRR) and strata ----------
    MARKS["t14"] = len(L)
    task_mrr = {}
    L += ["## Table 14. Mean reciprocal rank of the first changed file (valid runs) and F1 by number of changed paths", "",
          "| Condition | Valid runs | MRR (valid) | MRR (all runs, lenient) | No hit (valid) | F1: 2 paths | F1: 3-5 paths | F1: 6-12 paths |", "|---|---|---|---|---|---|---|---|"]
    strata = [("2", lambda n: n == 2), ("3-5", lambda n: 3 <= n <= 5), ("6-12", lambda n: n >= 6)]
    for c in CONDITIONS:
        rr, rr_all, nohit, nvalid = [], [], 0, 0
        per_task_rr = defaultdict(list)
        for _, runs, _ in repeats:
            for t in tasks:
                art = runs.get((t, c))
                if not art:
                    continue
                run_ = art["model_run"]
                if run_["status"] == "ok":
                    lp = [x["path"] for x in run_.get("predictions") or []][:10]
                else:
                    lp = [x["path"] for x in (run_.get("path_diagnostics") or {}).get("paths", []) if x.get("valid")][:10]
                rks = [lp.index(g) + 1 for g in gold[t] if g in lp]
                rr_all.append(1 / min(rks) if rks else 0.0)
                per_task_rr[t].append(rr_all[-1])
                if run_["status"] != "ok":
                    continue
                nvalid += 1
                pr = ranked(art)[:10]
                ranks = [pr.index(g) + 1 for g in gold[t] if g in pr]
                if ranks:
                    rr.append(1 / min(ranks))
                else:
                    rr.append(0.0)
                    nohit += 1
        cells = []
        for _, f in strata:
            v = [task_f1_zero[c][t] for t in tasks if t in task_f1_zero[c] and f(len(gold[t]))]
            cells.append(f"{fmt(mean(v))} (n={len(v)})")
        L.append(f"| {SHORT[c]} | {nvalid} | {fmt(mean(rr))} | {fmt(mean(rr_all))} | {nohit} | " + " | ".join(cells) + " |")
        N[f"mrrAll{SHORT[c]}"] = fmt(mean(rr_all))
        task_mrr[c] = {t: mean(v) for t, v in per_task_rr.items()}
        N[f"mrr{SHORT[c]}"] = fmt(mean(rr))
        N[f"nohit{SHORT[c]}"] = nohit
        N[f"nvalid{SHORT[c]}"] = nvalid
    L.append("")
    MARKS["t14"] = (MARKS["t14"], len(L))

    MARKS["t15"] = len(L)
    L += ["## Table 15. Task-level MRR (lenient, all runs) against C0 (exploratory, added after seeing the F1 results)", "",
          "| Comparison | n | Mean ΔMRR | 95% CI | dz | p | better/tie/worse |", "|---|---|---|---|---|---|---|"]
    for c in CONDITIONS[1:]:
        common = [t for t in tasks if t in task_mrr[c] and t in task_mrr["C0_CAND"]]
        d = np.array([task_mrr[c][t] - task_mrr["C0_CAND"][t] for t in common])
        lo, hi = boot_ci(d)
        dz = d.mean() / d.std(ddof=1) if len(d) > 1 and d.std(ddof=1) > 0 else float("nan")
        nz = d[d != 0]
        pv = stats.wilcoxon(nz).pvalue if len(nz) >= 1 else float("nan")
        L.append(f"| {SHORT[c]} vs C0 | {len(d)} | {d.mean():+.3f} | [{lo:+.3f}, {hi:+.3f}] | {fmt(dz, 2)} | {fmt(pv)} | "
                 f"{int((d > 0).sum())}/{int((d == 0).sum())}/{int((d < 0).sum())} |")
        N[f"mrrD{SHORT[c]}"] = f"{d.mean():+.3f}"
        N[f"mrrP{SHORT[c]}"] = fmt(pv)
    L.append("")
    MARKS["t15"] = (MARKS["t15"], len(L))


    # ---------- T16: consistency of the experimental environment ----------
    MARKS["t16"] = len(L)
    envs = defaultdict(int)
    digests = defaultdict(int)
    for _, runs, _ in repeats:
        for art in runs.values():
            e = art.get("run_meta", {}).get("environment", {})
            envs[(e.get("ollama_version"), e.get("python_version"), e.get("platform"))] += 1
            digests[art["model_run"].get("model_digest", "")[:12]] += 1
    L += ["## Table 16. Environment and model digest over all runs", "", "| Ollama | Python | Platform | Runs |", "|---|---|---|---|"]
    for (ol, py, pl), n in sorted(envs.items(), key=lambda kv: -kv[1]):
        L.append(f"| {ol} | {py} | {pl} | {n} |")
    L += ["", "Model digests: " + ", ".join(f"{d} ({n} runs)" for d, n in digests.items()), ""]
    MARKS["t16"] = (MARKS["t16"], len(L))
    N["envKinds"] = len(envs)
    N["digestKinds"] = len(digests)
    # prompt-hash identity across repeats
    same = total = 0
    for t in tasks:
        for c in CONDITIONS:
            hs = [runs[(t, c)]["model_run"]["prompt_sha256"] for _, runs, _ in repeats if (t, c) in runs]
            if len(hs) > 1:
                total += 1
                same += len(set(hs)) == 1
    L += [f"Prompt hash identical across all repeats in {same} of {total} cells.", ""]
    N["hashSame"] = same
    N["hashTotal"] = total


    # ---------- T17: repeat pairs, split by Ollama version ----------
    MARKS["t17"] = len(L)
    L += ["## Table 17. Repeat pairs: same Ollama version or not", "",
          "| Pair | Ollama versions (first / second) | Cells | Identical lists | Mean abs ΔF1 |", "|---|---|---|---|---|"]

    def vers(runs):
        return sorted({a.get("run_meta", {}).get("environment", {}).get("ollama_version", "?") for a in runs.values()})

    same_ver_cells = same_ver_ident = 0
    diff_ver_cells = diff_ver_ident = 0
    for (a, ra, _), (b, rb, _) in itertools.combinations(repeats, 2):
        va, vb = vers(ra), vers(rb)
        n = ident = 0
        ds = []
        for t in tasks:
            for c in CONDITIONS:
                if (t, c) in ra and (t, c) in rb:
                    n += 1
                    ident += ranked(ra[(t, c)]) == ranked(rb[(t, c)])
                    x, y = cell.get((a, t, c)), cell.get((b, t, c))
                    if x and y and x["valid"] and y["valid"]:
                        ds.append(abs(float(x["f1"]) - float(y["f1"])))
        L.append(f"| {a} vs {b} | {'/'.join(va)} vs {'/'.join(vb)} | {n} | {ident} | {fmt(mean(ds))} |")
        if len(va) == 1 and va == vb:
            same_ver_cells += n
            same_ver_ident += ident
        else:
            diff_ver_cells += n
            diff_ver_ident += ident
    L += ["", f"Same-version pairs: {same_ver_ident}/{same_ver_cells} identical lists. Mixed-version pairs: {diff_ver_ident}/{diff_ver_cells}.", ""]
    MARKS["t17"] = (MARKS["t17"], len(L))
    N["sameVerCells"] = same_ver_cells
    N["sameVerIdent"] = same_ver_ident
    N["diffVerCells"] = diff_ver_cells
    N["diffVerIdent"] = diff_ver_ident

    for name, (a, b) in MARKS.items():
        tabs = md_tables(L[a:b])
        for i, trows in enumerate(tabs):
            suffix = "" if i == 0 else f"_{i + 1}"
            (out / f"tab_{name}{suffix}.tex").write_text(tex_table(trows), encoding="utf-8")
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    with (out / "numbers.tex").open("w", encoding="utf-8") as fh:
        fh.write("% generated by scripts/final_analysis.py; do not edit by hand\n")
        for k, v in sorted(N.items()):
            fh.write(f"\\newcommand{{\\num{tex_name(k)}}}{{{v}}}\n")

    # ---------- figures ----------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    xs = np.arange(len(CONDITIONS))
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    rng = np.random.default_rng(SEED)
    for i, c in enumerate(CONDITIONS):
        z = list(task_f1_zero[c].values())
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(z)), z, s=7, color="#9aa5b1", zorder=2)
        ax.errorbar(i, mean(z), yerr=sd(z) / np.sqrt(len(z)), fmt="o", color="#1f3a5f", capsize=3, zorder=3)
    ax.axhline(mean(base["historical_cochange"]), color="#b5651d", ls="--", lw=1, label="co-change baseline")
    ax.axhline(mean(base["dependency"]), color="#6b8e23", ls=":", lw=1, label="dependency baseline")
    ax.set_xticks(xs, [SHORT[c] for c in CONDITIONS])
    ax.set_ylabel("Task F1 (rejected = 0)")
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "fig_f1.pdf")
    plt.close(fig)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(3.4, 2.0))
    ins = [float(N[f"in{SHORT[c]}"].replace(",", "")) for c in CONDITIONS]
    lats = [float(N[f"lat{SHORT[c]}"]) for c in CONDITIONS]
    a1.bar(xs, ins, color="#1f3a5f")
    a1.set_xticks(xs, [SHORT[c] for c in CONDITIONS])
    a1.set_ylabel("Input tokens")
    a2.bar(xs, lats, color="#6b7c93")
    a2.set_xticks(xs, [SHORT[c] for c in CONDITIONS])
    a2.set_ylabel("Latency (s)")
    fig.tight_layout()
    fig.savefig(out / "fig_cost.pdf")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for i, c in enumerate(CONDITIONS):
        for t in tasks:
            vals = [cell[(n, t, c)] for n in names if (n, t, c) in cell]
            ys = [float(v["f1"]) if v["valid"] else np.nan for v in vals]
            ax.plot(i + np.linspace(-0.15, 0.15, len(ys)) + rng.uniform(-0.02, 0.02), ys, "-o", ms=2, lw=0.6, color="#1f3a5f", alpha=0.45)
    ax.set_xticks(xs, [SHORT[c] for c in CONDITIONS])
    ax.set_ylabel("F1 of one task-condition cell")
    fig.tight_layout()
    fig.savefig(out / "fig_repeat.pdf")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.4, 2.2))
    for i, c in enumerate(CONDITIONS):
        z = list(task_f1_zero[c].values())
        x = float(N[f"in{SHORT[c]}"].replace(",", ""))
        ax.errorbar(x, mean(z), yerr=sd(z) / np.sqrt(len(z)), fmt="o", color="#1f3a5f", capsize=3)
        ax.annotate(SHORT[c], (x, mean(z)), textcoords="offset points", xytext=(5, 5), fontsize=7)
    ax.set_xlabel("Mean input tokens per run")
    ax.set_ylabel("Task F1 (rejected = 0)")
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    fig.savefig(out / "fig_tradeoff.pdf")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.4, 2.2))
    for i, c in enumerate(CONDITIONS):
        v = list(task_mrr[c].values())
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(v)), v, s=7, color="#9aa5b1", zorder=2)
        ax.errorbar(i, mean(v), yerr=sd(v) / np.sqrt(len(v)), fmt="o", color="#1f3a5f", capsize=3, zorder=3)
    ax.set_xticks(xs, [SHORT[c] for c in CONDITIONS])
    ax.set_ylabel("Task MRR of first changed file")
    ax.set_ylim(-0.02, 1.05)
    fig.tight_layout()
    fig.savefig(out / "fig_mrr.pdf")
    plt.close(fig)
    print(f"wrote {out} ({len(rows)} runs, {len(tasks)} tasks, {len(names)} repeats)")


if __name__ == "__main__":
    main()
