"""Report Japanese characters left in slide text of a translated deck.

Usage: python check.py deck.pptx
Layouts/masters (e.g. sensitivity labels) and pictures are not checked.
"""
import re
import sys
import zipfile

from lxml import etree

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
JP = re.compile(r"[　-ヿ一-鿿＀-￯]")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    z = zipfile.ZipFile(sys.argv[1])
    names = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                   key=lambda n: int(re.search(r"(\d+)\.xml", n).group(1)))
    hits = 0
    for n in names:
        for p in etree.fromstring(z.read(n)).iter(f"{{{A}}}p"):
            txt = "".join(t.text or "" for t in p.iter(f"{{{A}}}t"))
            if JP.search(txt):
                hits += 1
                print(f"{n}: {txt}")
    print(f"{hits} paragraph(s) with Japanese characters")


if __name__ == "__main__":
    main()
