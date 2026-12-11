"""Unpack a .pptx and collect unique source-language paragraphs from its slides.

Usage: python extract.py deck.pptx workdir
  -> workdir/unpacked/   extracted package
  -> workdir/src.json    list of unique paragraphs containing Japanese text
"""
import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
JP = re.compile(r"[　-ヿ一-鿿＀-￯]")


def main():
    deck, work = Path(sys.argv[1]), Path(sys.argv[2])
    unpacked = work / "unpacked"
    zipfile.ZipFile(deck).extractall(unpacked)

    files = sorted((unpacked / "ppt/slides").glob("slide*.xml"),
                   key=lambda p: int(re.search(r"\d+", p.stem).group()))
    # Notes, diagrams and charts are reported so they are not silently missed
    extras = [p for d in ("notesSlides", "diagrams", "charts")
              for p in (unpacked / "ppt" / d).glob("*.xml")]

    seen = []
    for f in files:
        for p in etree.parse(str(f)).iter(f"{{{A}}}p"):
            txt = "".join(t.text or "" for t in p.iter(f"{{{A}}}t"))
            if JP.search(txt) and txt not in seen:
                seen.append(txt)

    extra_hits = []
    for f in extras:
        tree = etree.parse(str(f))
        if any(JP.search(t.text or "") for t in tree.iter(f"{{{A}}}t")):
            extra_hits.append(str(f.relative_to(unpacked)))

    (work / "src.json").write_text(json.dumps(seen, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(seen)} unique paragraphs -> {work / 'src.json'}")
    if extra_hits:
        print("WARNING: Japanese text also found in (not handled by apply.py):")
        for h in extra_hits:
            print("  ", h)


if __name__ == "__main__":
    main()
