r"""Compile the report and one-pager (run with the shared Typst venv from the portfolio root).

    ..\_tools\.venv\Scripts\python ecg-arrhythmia/report/build.py
"""
import sys

import typst

sys.stdout.reconfigure(encoding="utf-8")
for src, out in (("ecg-arrhythmia/report/report.typ", "ecg-arrhythmia/report/ecg-arrhythmia-report.pdf"),
                 ("ecg-arrhythmia/onepager/onepager.typ", "ecg-arrhythmia/onepager/ecg-arrhythmia-onepager.pdf")):
    try:
        typst.compile(src, output=out, root=".")
        print("ok", out)
    except typst.TypstError as e:
        print(getattr(e, "diagnostic", e))
