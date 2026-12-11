# Translate paragraphs in masters, layouts and notes inside a pptx (zip in -> zip out).
import zipfile, re, json, sys
from lxml import etree
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
JP = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff\uff01-\uff5e]')
src, dst, trf = sys.argv[1:4]
tr = json.load(open(trf, encoding='utf-8'))
PAT = re.compile(r'ppt/(slideMasters|slideLayouts|notesMasters|notesSlides)/[^/]+\.xml$')
missing = set()
zin = zipfile.ZipFile(src)
with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
    for it in zin.infolist():
        d = zin.read(it.filename)
        if PAT.match(it.filename):
            t = etree.fromstring(d); ch = False
            for p in t.iter(A + 'p'):
                s = ''.join(x.text or '' for x in p.iter(A + 't'))
                if not JP.search(s): continue
                if s not in tr: missing.add(s); continue
                runs = [r for r in p if r.tag in (A + 'r', A + 'fld')]
                first = next((r for r in runs if (r.find(A + 't').text or '').strip()), runs[0])
                first.find(A + 't').text = tr[s]
                rpr = first.find(A + 'rPr')
                if rpr is None:
                    rpr = etree.Element(A + 'rPr'); first.insert(0, rpr)
                rpr.set('lang', 'en-US')
                for r in runs:
                    if r is not first: p.remove(r)
                for br in p.findall(A + 'br'): p.remove(br)
                ch = True
            if ch: d = etree.tostring(t, xml_declaration=True, encoding='UTF-8', standalone=True)
        z.writestr(it, d)
print('missing', len(missing)); [print(' ', m) for m in missing]
