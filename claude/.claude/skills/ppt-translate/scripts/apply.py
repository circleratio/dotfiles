"""Replace source paragraphs with translations and repack the deck.

Usage: python apply.py workdir out.pptx [--latin-font Arial]
  reads workdir/unpacked/ and workdir/tr.json ({source paragraph: translation})

Per paragraph: the translation goes into the first non-empty run (keeping its
formatting), other runs and <a:br> are removed, lang is set to en-US and the
Latin font is switched to a narrow face (Meiryo UI Latin glyphs are very wide).
East Asian vertical text (eaVert) is turned into rotated text (vert).
"""
import argparse
import json
import os
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
JP = re.compile(r"[　-ヿ一-鿿＀-￯]")
q = lambda t: f"{{{A}}}{t}"
AFTER_LATIN = {q(t) for t in ("ea", "cs", "sym", "hlinkClick", "hlinkMouseOver", "rtl", "extLst")}


def set_latin(rpr, font):
    lat = rpr.find(q("latin"))
    if lat is None:
        lat = etree.Element(q("latin"))
        nxt = [c for c in rpr if c.tag in AFTER_LATIN]
        if nxt:
            nxt[0].addprevious(lat)
        else:
            rpr.append(lat)
    lat.set("typeface", font)
    for k in ("panose", "pitchFamily", "charset"):
        lat.attrib.pop(k, None)


def translate_slides(unpacked, tr, font):
    missing = []
    for f in sorted((unpacked / "ppt/slides").glob("slide*.xml")):
        tree = etree.parse(str(f))
        changed = False
        for p in tree.iter(q("p")):
            txt = "".join(t.text or "" for t in p.iter(q("t")))
            if not JP.search(txt):
                continue
            if txt not in tr:
                missing.append(txt)
                continue
            runs = [r for r in p if r.tag in (q("r"), q("fld"))]
            # Fall back to the first run for whitespace-only paragraphs (e.g. a lone U+3000)
            first = next((r for r in runs if (r.find(q("t")).text or "").strip()), runs[0])
            first.find(q("t")).text = tr[txt]
            rpr = first.find(q("rPr"))
            if rpr is None:
                rpr = etree.Element(q("rPr"))
                first.insert(0, rpr)
            rpr.set("lang", "en-US")
            if font:
                set_latin(rpr, font)
            for r in runs:
                if r is not first:
                    p.remove(r)
            for br in p.findall(q("br")):
                p.remove(br)
            changed = True
        for bp in tree.iter(q("bodyPr")):
            if bp.get("vert") == "eaVert":
                bp.set("vert", "vert")
                changed = True
        if changed:
            tree.write(str(f), xml_declaration=True, encoding="UTF-8", standalone=True)
    return missing


def pack(unpacked, out):
    out = Path(out)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(unpacked / "[Content_Types].xml", "[Content_Types].xml")
        for d, _, fs in os.walk(unpacked):
            for name in fs:
                full = Path(d) / name
                rel = full.relative_to(unpacked).as_posix()
                if rel != "[Content_Types].xml":
                    z.write(full, rel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workdir")
    ap.add_argument("out")
    ap.add_argument("--latin-font", default="Arial")
    a = ap.parse_args()
    work = Path(a.workdir)
    tr = json.loads((work / "tr.json").read_text(encoding="utf-8"))
    missing = translate_slides(work / "unpacked", tr, a.latin_font)
    if missing:
        print("ERROR: untranslated paragraphs (add them to tr.json):")
        for m in missing:
            print("  ", m)
        sys.exit(1)
    pack(work / "unpacked", a.out)
    print("packed ->", a.out)


if __name__ == "__main__":
    main()
