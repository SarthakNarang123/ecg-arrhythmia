"""Generate report/tables.typ: every number the report quotes, read from results/.

Run from the repo root:  python report/make_tables.py
The hand-written prose in report/prose.typ only refers to the names defined here.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f} %"


def f3(x: float) -> str:
    return f"{x:.3f}"


def ci(t) -> str:
    """(point, lo, hi) -> '0.514 [0.47, 0.58]'."""
    return f"{t[0]:.3f} [{t[1]:.2f}, {t[2]:.2f}]"


def ci_pct(t) -> str:
    return f"{100 * t[0]:.1f} % [{100 * t[1]:.0f}, {100 * t[2]:.0f}]"


def s(x) -> str:
    return '"' + str(x).replace('"', '\\"') + '"'


def cells(rows) -> str:
    return ",\n  ".join(", ".join(f"[{c}]" for c in r) for r in rows)


def table(name, label, caption, header, rows, columns=None, align=None) -> str:
    n = len(header)
    columns = columns or f"({', '.join(['auto'] * n)})"
    align = align or f"(left, {', '.join(['right'] * (n - 1))})"
    hdr = ", ".join(f"[{h}]" for h in header)
    return (f"#let {name} = [#figure(result-table(columns: {columns}, align: {align}, header: ({hdr},),\n  "
            f"{cells(rows)},\n), caption: [{caption}]) <{label}>]\n")


def main() -> None:
    det = json.loads((R / "detection.json").read_text())
    cls = json.loads((R / "classification.json").read_text())
    p2 = json.loads((R / "phase2" / "phase2.json").read_text())
    cnn_path = R / "phase2" / "cnn_template.json"
    cnn2 = json.loads(cnn_path.read_text()) if cnn_path.exists() else None  # None only while it is still running
    out = ['#import "../../_templates/report.typ": result-table\n']
    v: dict[str, str] = {}

    # ---- detection ----------------------------------------------------------
    g, g2 = det["gross"]["paper"], det["gross"]["no_irregular_halving"]
    v |= {"pt-se": pct(g["se"], 2), "pt-ppv": pct(g["ppv"], 2), "pt-nbeats": f"{g['tp'] + g['fn']:,}",
          "pt-dfn": f"{g2['fn'] - g['fn']:,}", "pt-dfp": f"{g['fp'] - g2['fp']:,}",
          "pt-peak": f"{det['filters']['pt_peak_Hz']:.1f}"}
    fl = det["filters"]
    v |= {"bp60": f"{fl['bandpass_dB_at_60Hz']:.1f}", "casc60": f"{fl['cascade_dB_at_60Hz']:.1f}",
          "casc10": f"{fl['cascade_dB_at_10Hz']:.2f}"}
    out.append(table("filter-table", "tab-filters",
                     "Measured effective (forward-backward) attenuation of the front end. Source: `results/detection.json`.",
                     ["Response", "Value"],
                     [["Band-pass alone at 60 Hz", f"{fl['bandpass_dB_at_60Hz']:.1f} dB"],
                      ["Band-pass + notch at 60 Hz", f"{fl['cascade_dB_at_60Hz']:.1f} dB"],
                      ["Band-pass + notch at 0.1 Hz", f"{fl['cascade_dB_at_0.1Hz']:.1f} dB"],
                      ["Band-pass + notch at 10 Hz", f"{fl['cascade_dB_at_10Hz']:.2f} dB"],
                      ["Peak of Pan-Tompkins band-pass × derivative", f"{fl['pt_peak_Hz']:.1f} Hz"]]))
    out.append(table("detect-table", "tab-detect",
                     "Pan-Tompkins on all 48 MIT-BIH records, 150 ms matching window. Source: `results/detection.json`.",
                     ["Variant", "TP", "FN", "FP", "Se", "PPV", "F1"],
                     [[n, f"{x['tp']:,}", f"{x['fn']:,}", f"{x['fp']:,}", pct(x["se"], 2), pct(x["ppv"], 2), pct(x["f1"], 2)]
                      for n, x in (("Paper decision rules", g), ("Without irregular-RR halving", g2))]))
    per = {}
    with open(R / "detection_per_record.csv") as fh:
        for row in csv.DictReader(fh):
            per.setdefault(row["record"], {})[row["variant"]] = row
    worst = sorted(per, key=lambda r: -int(per[r]["paper"]["fp"]) - int(per[r]["paper"]["fn"]))[:6]
    out.append(table("worst-records-table", "tab-worst",
                     "The six records with the most detection errors (FN + FP) under the paper's rules. Source: `results/detection_per_record.csv`.",
                     ["Record", "FN (paper)", "FP (paper)", "FN (no halving)", "FP (no halving)"],
                     [[r, per[r]["paper"]["fn"], per[r]["paper"]["fp"], per[r]["no_irregular_halving"]["fn"],
                       per[r]["no_irregular_halving"]["fp"]] for r in worst]))

    # ---- counts ---------------------------------------------------------------
    c1, c2 = cls["counts"]["DS1"], cls["counts"]["DS2"]
    v |= {"ds2-s": f"{c2[1]:,}", "ds2-q": str(c2[4]), "s232": f"{json.loads((R / 'class_counts_per_record.json').read_text())['232']['S']:,}"}
    out.append(table("counts-table", "tab-counts",
                     "Beats per AAMI class in the inter-patient sets (after edge trimming). Source: `results/classification.json`.",
                     ["Set", "N", "S", "V", "F", "Q", "Total"],
                     [["DS1 (train)", *[f"{x:,}" for x in c1], f"{sum(c1):,}"],
                      ["DS2 (test)", *[f"{x:,}" for x in c2], f"{sum(c2):,}"]]))

    # ---- phase 1 -------------------------------------------------------------
    ig, ic, tg, tc = cls["inter"]["gbm"], cls["inter"]["cnn"], cls["intra"]["gbm"], cls["intra"]["cnn"]
    med = next(r for r in ic["runs"] if r["seed"] == ic["median_seed"])
    v |= {"inter-gbm-f1": f3(ig["macro_f1_NSVF"]), "intra-gbm-f1": f3(tg["macro_f1_NSVF"]),
          "intra-cnn-f1": f3(tc["macro_f1_mean"]), "cnn-inter-f1": f3(ic["macro_f1_mean"]),
          "leak-gap": f"{min(tg['macro_f1_NSVF'] - ig['macro_f1_NSVF'], tc['macro_f1_mean'] - ic['macro_f1_mean']):.2f}"
                      f"-{max(tg['macro_f1_NSVF'] - ig['macro_f1_NSVF'], tc['macro_f1_mean'] - ic['macro_f1_mean']):.2f}",
          "v-se-inter": pct(ig["per_class"]["V"]["se"]), "v-ppv-inter": pct(ig["per_class"]["V"]["ppv"]),
          "s-se-inter": pct(ig["per_class"]["S"]["se"]), "cnn-v-ppv": pct(med["per_class"]["V"]["ppv"])}
    lo, hi = ig["macro_f1_ci95_record_bootstrap"]
    rows = []
    for name, x, f1 in (("GBM, inter-patient", ig, f"{ig['macro_f1_NSVF']:.3f} [{lo:.2f}, {hi:.2f}]"),
                        ("CNN, inter-patient (median seed)", med, f"{ic['macro_f1_mean']:.3f} ± {ic['macro_f1_std']:.3f}"),
                        ("GBM, intra-patient", tg, f3(tg["macro_f1_NSVF"])),
                        ("CNN, intra-patient (median seed)", next(r for r in tc["runs"] if r["seed"] == tc["median_seed"]),
                         f"{tc['macro_f1_mean']:.3f} ± {tc['macro_f1_std']:.3f}")):
        pc = x["per_class"]
        rows.append([name, f1] + [f"{100 * pc[c]['se']:.1f} / {100 * pc[c]['ppv']:.1f}" for c in "NSVF"])
    out.append(table("phase1-table", "tab-phase1",
                     "Phase-1 results. Macro-F1 over N, S, V, F: GBM with 95 % patient-bootstrap CI; CNN as mean ± sd over 3 seeds. "
                     "Per-class columns: Se / PPV in % (CNN rows: median seed). Source: `results/classification.json`.",
                     ["Model, protocol", "Macro-F1", "N", "S", "V", "F"], rows,
                     columns="(auto, auto, auto, auto, auto, auto)"))

    # ---- phase 2 ---------------------------------------------------------------
    fin = p2["final"]
    for key in ("gbm_selected", "phase1_gbm", "lda_selected", "gbm_rr_only"):
        v[f"{key}-f1"] = ci(fin["macro_f1"][key])
        v[f"{key}-ses"] = ci_pct(fin["se_S"][key])
        v[f"{key}-sef"] = ci_pct(fin["se_F"][key])
        v[f"{key}-sev"] = ci_pct(fin["se_V"][key])
        v[f"{key}-ppvs"] = pct(fin["per_class"][key]["S"]["ppv"])
    for k, t in (("d-gbm-f1", fin["macro_f1"]["gbm_selected - phase1_gbm"]),
                 ("d-gbm-ses", fin["se_S"]["gbm_selected - phase1_gbm"]),
                 ("d-lda-f1", fin["macro_f1"]["lda_selected - phase1_gbm"]),
                 ("d-lda-ses", fin["se_S"]["lda_selected - phase1_gbm"])):
        v[k] = f"{t[0]:+.3f} [{t[1]:+.2f}, {t[2]:+.2f}]"
    for k in ("lda", "gbm"):
        sel = p2["selected"][k]
        v[f"sel-{k}-features"] = sel["features"]
        v[f"sel-{k}-power"] = str(sel["power"])
        v[f"sel-{k}-tuned"] = "yes" if sel["tuned"] else "no"
        v[f"sel-{k}-cv"] = f3(sel["cv_macro_f1"])
        v[f"sel-{k}-scales"] = ", ".join(f"{x:.2g}" for x in sel["scales"][1:4])
    if cnn2:
        v["cnn2-f1"] = f"{cnn2['macro_f1_mean']:.3f} ± {cnn2['macro_f1_std']:.3f}"
        v["cnn2-ses"] = ci_pct(cnn2["median_seed_ci"]["se_S"])
        v["cnn2-f1-ci"] = ci(cnn2["median_seed_ci"]["macro_f1"])
    else:
        v["cnn2-f1"] = v["cnn2-ses"] = v["cnn2-f1-ci"] = "PENDING"

    rows = []
    for name, key in (("Phase-1 GBM (all features)", "phase1_gbm"), ("GBM, RR features only", "gbm_rr_only"),
                      ("LDA, selected by DS1 CV", "lda_selected"), ("GBM, selected by DS1 CV", "gbm_selected")):
        pc = fin["per_class"][key]
        rows.append([name, ci(fin["macro_f1"][key]), ci_pct(fin["se_S"][key]), pct(pc["S"]["ppv"]),
                     f"{100 * pc['V']['se']:.1f} / {100 * pc['V']['ppv']:.1f}", f"{100 * pc['F']['se']:.1f}"])
    rows.append(["CNN + patient channel (3 seeds)", v["cnn2-f1"], v["cnn2-ses"] + " †", "", "", ""])
    out.append(table("final-table", "tab-final",
                     "DS2 (unseen patients) results of the phase-2 configurations, 95 % patient-bootstrap CIs in brackets. "
                     "V column: Se / PPV in %. † median seed. Source: `results/phase2/phase2.json`, `results/phase2/cnn_template.json`.",
                     ["Configuration", "Macro-F1", "S Se", "S PPV", "V Se / PPV", "F Se"], rows,
                     columns="(auto, auto, auto, auto, auto, auto)"))

    def abl_rows(stage):
        return [[r["model"].upper(), r["features"], r["power"], "yes" if r["tuned"] else "no",
                 *(f"{r[k]:.3f}" if isinstance(r[k], float) else r[k] for k in ("cv_macro_f1", "cv_se_S", "ds2_macro_f1", "ds2_se_S"))]
                for r in p2[stage]]
    out.append(table("stagea-table", "tab-stagea",
                     "Stage A, feature-block ablation (class-weight power 0.5, no threshold tuning). CV = pooled out-of-fold on DS1 "
                     "(used for selection); DS2 shown for information. Source: `results/phase2/ablation.csv`.",
                     ["Model", "Features", "p", "Tuned", "CV F1", "CV S Se", "DS2 F1", "DS2 S Se"], abl_rows("stageA"),
                     align="(left, left, right, center, right, right, right, right)"))
    out.append(table("stageb-table", "tab-stageb",
                     "Stage B, class-weight power p and post-hoc threshold tuning, on each model's CV-best feature set. "
                     "Source: `results/phase2/ablation.csv`.",
                     ["Model", "Features", "p", "Tuned", "CV F1", "CV S Se", "DS2 F1", "DS2 S Se"], abl_rows("stageB"),
                     align="(left, left, right, center, right, right, right, right)"))
    hp_rows = [[json.dumps(r["hp"]).replace('"', ""), f3(r["cv_macro_f1"]), f3(r["cv_se_S"]), f3(r["ds2_macro_f1"]),
                f3(r["ds2_se_S"])] for r in p2["stageC"]]
    out.append(table("stagec-table", "tab-stagec",
                     "Stage C, GBM hyperparameters (others as phase 1). Source: `results/phase2/ablation.csv`.",
                     ["Overrides", "CV F1", "CV S Se", "DS2 F1", "DS2 S Se"], hp_rows))
    out.append(table("selected-hp-table", "tab-selected",
                     "Configurations selected by DS1 cross-validation. Scales: multipliers on the S, V, F probabilities.",
                     ["Model", "Features", "Weight power p", "Thresholds tuned", "S, V, F scales", "CV macro-F1"],
                     [[k.upper(), v[f"sel-{k}-features"], v[f"sel-{k}-power"], v[f"sel-{k}-tuned"], v[f"sel-{k}-scales"],
                       v[f"sel-{k}-cv"]] for k in ("lda", "gbm")], align="(left, left, right, center, left, right)"))
    out.append("#let gbm-hp = " + s(json.dumps(p2["selected"]["gbm"]["hp"]).replace('"', "")) + "\n")

    for k, x in v.items():
        out.append(f"#let {k} = {s(x)}\n")
    (ROOT / "report" / "tables.typ").write_text("".join(out), encoding="utf-8")
    print(f"wrote {len(v)} values and tables")


if __name__ == "__main__":
    main()
