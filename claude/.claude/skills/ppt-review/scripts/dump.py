"""Dump per-slide text and formatting facts of a .pptx for review.

Usage: python dump.py deck.pptx [out.md]
Per slide: hidden flag, title, paragraphs, fonts used, font sizes, shadowed text,
notes presence. Also lists layout/master texts (e.g. sensitivity labels).
Output is UTF-8 (avoids cp932 mojibake on the Windows console).
"""
import re
import sys
import zipfile
from collections import Counter

from lxml import etree

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"a": A, "p": P, "r": R}


def slide_order(z):
    pres = etree.fromstring(z.read("ppt/presentation.xml"))
    rels = etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    return ["ppt/" + target[s.get(f"{{{R}}}id")].lstrip("/").removeprefix("ppt/")
            for s in pres.iterfind(".//p:sldId", NS)]


def para_texts(root):
    out = []
    for p in root.iter(f"{{{A}}}p"):
        t = "".join(x.text or "" for x in p.iter(f"{{{A}}}t")).strip()
        if t:
            out.append(t)
    return out


def main():
    z = zipfile.ZipFile(sys.argv[1])
    names = set(z.namelist())
    lines = []
    for i, name in enumerate(slide_order(z), 1):
        root = etree.fromstring(z.read(name))
        hidden = root.get("show") == "0"
        title = ""
        for sp in root.iterfind(".//p:sp", NS):
            ph = sp.find(".//p:nvPr/p:ph", NS)
            if ph is not None and ph.get("type") in ("title", "ctrTitle"):
                title = " ".join(para_texts(sp))
        fonts = Counter(e.get("typeface") for e in root.iter(f"{{{A}}}latin", f"{{{A}}}ea"))
        sizes = Counter(int(r.get("sz")) / 100 for r in root.iter(f"{{{A}}}rPr", f"{{{A}}}defRPr") if r.get("sz"))
        shadow = any(r.find(".//a:effectLst/a:outerShdw", NS) is not None for r in root.iter(f"{{{A}}}rPr"))
        pics = len(root.findall(".//p:pic", NS))
        rels_name = name.replace("slides/", "slides/_rels/") + ".rels"
        has_notes = rels_name in names and b"notesSlide" in z.read(rels_name)
        notes_text = []
        if has_notes:
            rel = etree.fromstring(z.read(rels_name))
            for r in rel:
                if "notesSlide" in r.get("Type"):
                    nroot = etree.fromstring(z.read("ppt/" + r.get("Target").replace("../", "")))
                    notes_text = [t for t in para_texts(nroot) if not t.isdigit()]
        lines.append(f"## Slide {i}{' (HIDDEN)' if hidden else ''}: {title or '(no title placeholder)'}")
        lines.append(f"- fonts: {dict(fonts)}")
        lines.append(f"- sizes(pt): {dict(sorted(sizes.items()))}")
        lines.append(f"- text shadow: {shadow} / pictures: {pics} / notes: {'yes' if notes_text else 'no'}")
        lines.append(f"- chars: {sum(len(t) for t in para_texts(root))}")
        lines.append("")
        lines += [f"    {t}" for t in para_texts(root)]
        if notes_text:
            lines.append("  [notes]")
            lines += [f"    {t}" for t in notes_text]
        lines.append("")

    lines.append("## Layout / master texts")
    seen = set()
    for n in sorted(names):
        if re.match(r"ppt/(slideLayouts|slideMasters)/[^/]+\.xml$", n):
            for t in para_texts(etree.fromstring(z.read(n))):
                if t not in seen and not re.fullmatch(r"[‹#›\d]+|.*(マスター|Master|レベル|level).*", t):
                    seen.add(t)
                    lines.append(f"    {t}  ({n})")

    out = "\n".join(lines)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w", encoding="utf-8").write(out)
        print("written:", sys.argv[2])
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
