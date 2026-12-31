"""Real software job ads: Wyrich and Montgomery, "What's in a Software Engineering Job Posting?", CC BY 4.0, Zenodo 17878061.

usage: python3 -m tests.bonus.real.ads UNPACKED_FOLDER OUT_FOLDER
Writes dev.json and sealed.json, 50 ads each. The split depends only on the ad number and a fixed word.
"""

import csv
import hashlib
import json
from pathlib import Path
import sys

# Lines that people labelled with one of these themes describe the employer, the culture or the benefits.
NOT_ASKED = ("Mission & Impact", "Fast & Evolving", "Social", "Genuine", "Caring", "Innovative", "DEI Compliance", "DEI Appreciation",
             "Working Location", "Incentive to Work from Office", "Time Off", "Remuneration", "Physical & Mental Health Offers", "Insurance Offers")


def load(folder):
    csv.field_size_limit(10 ** 9)
    ads = {}
    with (Path(folder) / "SEJP/4_label_transformation/output/jp_text_them_df.tsv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            ad = ads.setdefault(row["JPID"], {"id": row["JPID"], "lines": [], "not_asked": []})
            ad["lines"].append(" ".join(row["Text"].split()))
            if any(row[theme] == "True" for theme in NOT_ASKED):
                ad["not_asked"].append(len(ad["lines"]))
    return ads


def main(folder, out):
    ads = load(folder)
    order = sorted(ads, key=lambda name: hashlib.sha256(f"bonus-2026-12-29 {name}".encode()).hexdigest())
    Path(out).mkdir(parents=True, exist_ok=True)
    for name, chosen in (("dev", order[:50]), ("sealed", order[50:])):
        (Path(out) / f"{name}.json").write_text(json.dumps([ads[key] for key in chosen], indent=1, ensure_ascii=False) + "\n")
        print(name, len(chosen), "ads", sum(len(ads[key]["lines"]) for key in chosen), "lines")


if __name__ == "__main__":
    main(*sys.argv[1:])
