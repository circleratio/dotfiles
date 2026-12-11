"""Check formatting consistency from format_dump.ps1 output.

Usage: python format_check.py format.json [--latin "Segoe UI"] [--ea "Meiryo UI"]

Reports (UTF-8, markdown):
  - font combinations and runs that differ from the expected/majority fonts
  - title boxes whose position, size, weight, shadow, color, anchor or line
    spacing differ from the majority of titles
  - lead paragraphs (first text block under the title) with differing size/spacing
  - fractional font sizes
  - color palette with rarely used colors
  - shadowed text outside titles
Findings are candidates: decide in the review whether a difference is intentional.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict

TITLE_PH = {1, 3}  # ppPlaceholderTitle, ppPlaceholderCenterTitle
TITLE_MAX_TOP = 40.0  # pt; heading boxes near the top count as titles


def majority(values):
    c = Counter(values)
    return c.most_common(1)[0][0] if c else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--latin")
    ap.add_argument("--ea")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.load(open(a.json, encoding="utf-8-sig"))
    if isinstance(rows, dict):
        rows = [rows]
    for r in rows:  # COM returns single-precision floats (0.8999999)
        r["spaceWithin"] = round(r["spaceWithin"], 2)
        r["size"] = round(r["size"], 2)
    slides = [r for r in rows if r["where"].startswith("slide")]
    out = []

    # Fonts
    combos = Counter((r["latin"], r["ea"]) for r in rows)
    out.append("## フォント")
    out.append(f"- 組み合わせ: {dict(combos)}")
    exp_latin = a.latin or majority(r["latin"] for r in rows)
    exp_ea = a.ea or majority(r["ea"] for r in rows)
    out.append(f"- 基準: 欧文 {exp_latin} / 和文 {exp_ea}")
    for r in rows:
        if r["latin"] != exp_latin or r["ea"] != exp_ea:
            out.append(f"  - 不一致 {r['where']} '{r['shape']}': {r['latin']} / {r['ea']} {r['text']!r}")

    # Titles: one per slide (placeholder title, else first heading box near the top)
    titles = {}
    for w in dict.fromkeys(r["where"] for r in slides):
        firsts = [r for r in slides if r["where"] == w and r["para"] == 1]
        ph = [r for r in firsts if r.get("phType") in TITLE_PH]
        top = sorted((r for r in firsts if r["top"] <= TITLE_MAX_TOP), key=lambda r: r["top"])
        if ph or top:
            titles[w] = (ph or top)[0]
    out.append("\n## タイトル")
    keys = ["left", "top", "height", "size", "bold", "shadow", "color", "anchor", "spaceWithin", "latin"]
    if titles:
        ref = {k: majority(t[k] for t in titles.values()) for k in keys}
        out.append("- 基準（多数派）: " + ", ".join(f"{k}={ref[k]}" for k in keys))
        for w, t in sorted(titles.items(), key=lambda x: int(x[0][5:])):
            diff = [f"{k}={t[k]}" for k in keys if t[k] != ref[k]]
            mark = "差異: " + ", ".join(diff) if diff else "OK"
            out.append(f"  - {w}: {mark}  {t['text']!r}")
    else:
        out.append("- タイトルが見つからない")

    # Lead paragraph: first text box below each title
    out.append("\n## 冒頭の本文（タイトル直下の最初のテキスト）")
    by_shape = defaultdict(list)
    for r in slides:
        by_shape[(r["where"], r["shape"], r["top"])].append(r)
    leads = {}
    for w, t in titles.items():
        bottom = t["top"] + t["height"]
        cands = [(k, v) for k, v in by_shape.items()
                 if k[0] == w and k[2] >= bottom - 5 and k[2] <= bottom + 80 and v[0]["orientation"] == 1
                 and sum(len(x["text"]) for x in v) >= 40]
        if cands:
            k, v = min(cands, key=lambda kv: kv[0][2])
            leads[w] = {"shape": k[1], "size": majority(x["size"] for x in v),
                        "spaceWithin": majority(x["spaceWithin"] for x in v), "text": v[0]["text"]}
    if leads:
        ref_size = majority(l["size"] for l in leads.values())
        ref_sp = majority(l["spaceWithin"] for l in leads.values())
        out.append(f"- 基準（多数派）: size={ref_size}, spaceWithin={ref_sp}")
        for w, l in sorted(leads.items(), key=lambda x: int(x[0][5:])):
            diff = []
            if l["size"] != ref_size:
                diff.append(f"size={l['size']}")
            if l["spaceWithin"] != ref_sp:
                diff.append(f"spaceWithin={l['spaceWithin']}")
            out.append(f"  - {w} '{l['shape']}': {'差異: ' + ', '.join(diff) if diff else 'OK'}  {l['text'][:20]!r}")

    # Fractional sizes
    frac = [r for r in rows if r["size"] != int(r["size"])]
    out.append(f"\n## 小数の文字サイズ: {len(frac)} 件")
    for r in frac:
        out.append(f"  - {r['where']} '{r['shape']}': {r['size']}pt {r['text'][:25]!r}")

    # Colors
    colors = Counter(r["color"] for r in slides)
    out.append("\n## 文字色")
    out.append(f"- 使用色: {dict(colors.most_common())}")
    rare = [c for c, n in colors.items() if n <= 2]
    for r in slides:
        if r["color"] in rare:
            out.append(f"  - 使用が少ない色 #{r['color']}: {r['where']} '{r['shape']}' {r['text'][:25]!r}")

    # Shadows outside titles
    title_ids = {(w, t["shape"]) for w, t in titles.items()}
    sh = [r for r in slides if r["shadow"] == -1 and (r["where"], r["shape"]) not in title_ids]
    out.append(f"\n## タイトル以外の影付き文字: {len(sh)} 件")
    for r in sh:
        out.append(f"  - {r['where']} '{r['shape']}' {r['text'][:25]!r}")

    print("\n".join(out))


if __name__ == "__main__":
    main()
