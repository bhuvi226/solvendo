#!/usr/bin/env python3
"""Problem A — The Reconciler
Offline company matching using indexed candidate generation.
Standard library only.
"""
import csv
import re
import sys
import time
import unicodedata
from collections import defaultdict, Counter
from datetime import datetime

STOP = {
    "limited", "ltd", "inc", "incorporated", "corp", "corporation",
    "company", "co", "llc", "llp", "plc", "gmbh", "sarl", "sa",
    "bv", "nv", "pte", "pty", "limitedliabilitycompany"
}

def normalize(value):
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())

def name_parts(value):
    tokens = normalize(value).split()
    return tuple(t for t in tokens if t not in STOP and len(t) > 1)

def date_year(value):
    value = (value or "").strip()
    if not value:
        return ""
    for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d",
                "%d-%m-%Y", "%d %b %Y", "%d %B %Y",
                "%b %d, %Y", "%B %d, %Y"):
        try:
            return str(datetime.strptime(value, fmt).year)
        except ValueError:
            pass
    m = re.search(r"\b(18|19|20)\d{2}\b", value)
    return m.group(0) if m else ""

def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_name"] = name_parts(r.get("name", ""))
        r["_compact"] = "".join(r["_name"])
        r["_city"] = normalize(r.get("city", ""))
        r["_address"] = set(normalize(r.get("address_line", "")).split())
        r["_jur"] = normalize(r.get("jurisdiction", ""))
        r["_year"] = date_year(r.get("incorporated", ""))
        r["_name_set"] = set(r["_name"])
        compact = r["_compact"]
        r["_grams"] = {compact[i:i+2] for i in range(len(compact)-1)}
    return rows

def dice(a, b):
    if not a or not b:
        return 0.0
    common = len(a & b)
    return 2.0 * common / (len(a) + len(b))

def name_similarity(a, b):
    ta, tb = a["_name_set"], b["_name_set"]
    if not ta or not tb:
        return 0.0
    token_score = dice(ta, tb)
    ca, cb = a["_compact"], b["_compact"]
    if ca == cb:
        char_score = 1.0
    elif not ca or not cb:
        char_score = 0.0
    else:
        char_score = dice(a["_grams"], b["_grams"])
    return 0.58 * token_score + 0.42 * char_score

def score(a, b):
    ns = name_similarity(a, b)
    if ns == 0:
        return 0.0

    value = 0.72 * ns

    if a["_jur"] and b["_jur"]:
        value += 0.09 if a["_jur"] == b["_jur"] else -0.18

    if a["_city"] and b["_city"]:
        if a["_city"] == b["_city"]:
            value += 0.08
        elif a["_city"] in b["_city"] or b["_city"] in a["_city"]:
            value += 0.04

    if a["_address"] and b["_address"]:
        value += 0.08 * dice(a["_address"], b["_address"])

    if a["_year"] and b["_year"]:
        if a["_year"] == b["_year"]:
            value += 0.03
        else:
            value -= 0.04

    return max(0.0, min(1.0, value))

def build_index(rows):
    index = defaultdict(list)
    for i, r in enumerate(rows):
        # Index meaningful company-name tokens.
        for token in set(r["_name"]):
            index["n:" + token].append(i)
        # Additional location/address keys help recover unusual name variants.
        if r["_city"] and r["_jur"]:
            index["l:" + r["_jur"] + ":" + r["_city"]].append(i)
        for token in r["_address"]:
            if len(token) >= 4:
                index["a:" + token].append(i)
    return index

def candidates(a, index, b_rows, limit=140):
    scores = Counter()

    keys = ["n:" + t for t in set(a["_name"])]
    keys += ["a:" + t for t in a["_address"] if len(t) >= 4]

    if a["_city"] and a["_jur"]:
        keys.append("l:" + a["_jur"] + ":" + a["_city"])

    for key in keys:
        posting = index.get(key)
        if not posting:
            continue

        original_size = len(posting)
        weight = 1.0 / ((1.0 + original_size) ** 0.5)

        if original_size > 1500:
            posting = posting[:1500]

        for i in posting:
            scores[i] += weight

    return [i for i, _ in scores.most_common(limit)]

def evaluate(sample_path, predicted):
    truth = set()
    sampled_a = set()
    with open(sample_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            aid = row.get("a_record_id", "").strip()
            bid = row.get("b_record_id", "").strip()
            if aid:
                sampled_a.add(aid)
            if aid and bid:
                truth.add((aid, bid))

    got = {(a, b) for a, b in predicted if a in sampled_a}
    tp = len(got & truth)
    fp = len(got - truth)
    fn = len(truth - got)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else 0.0)
    print("Sample evaluation (only supplied sample, not hidden test):")
    print(f"TP={tp} FP={fp} FN={fn}")
    print(f"Precision={precision:.4f} Recall={recall:.4f} F1={f1:.4f}")

def main():
    if len(sys.argv) != 4:
        print("Usage: ./run.sh register_a.csv register_b.csv matches.csv")
        sys.exit(2)

    started = time.perf_counter()
    a_path, b_path, out_path = sys.argv[1:]
    print("Loading registers...", flush=True)
    a_rows = load_csv(a_path)
    b_rows = load_csv(b_path)

    print(f"Loaded A={len(a_rows):,}, B={len(b_rows):,}", flush=True)
    print("Building candidate index...", flush=True)
    index = build_index(b_rows)

    threshold = 0.66
    predicted = []
    print("Matching records...", flush=True)

    for pos, a in enumerate(a_rows, 1):
        cand = candidates(a, index, b_rows)
        best = []
        for j in cand:
            s = score(a, b_rows[j])
            if s >= threshold:
                best.append((s, j))

        # Keep all strong matches, not just one-to-one assignments.
        best.sort(reverse=True)
        for s, j in best:
            predicted.append((
                a.get("record_id", ""),
                b_rows[j].get("record_id", "")
            ))

        if pos % 10000 == 0:
            print(f"Processed {pos:,}/{len(a_rows):,}", flush=True)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(predicted)

    elapsed = time.perf_counter() - started
    print(f"Matches written: {len(predicted):,}")
    print(f"Elapsed: {elapsed:.2f} seconds")
    print(f"Output: {out_path}")

    if elapsed > 45:
        print("WARNING: 45-second target exceeded.")
    if elapsed > 90:
        print("WARNING: Official 90-second limit exceeded.")

    sample_path = "sample_key.csv"
    try:
        evaluate(sample_path, predicted)
    except FileNotFoundError:
        pass

if __name__ == "__main__":
    main()
