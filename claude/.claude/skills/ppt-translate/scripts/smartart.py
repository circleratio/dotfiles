import zipfile, json, re, sys
src, dst, mp = sys.argv[1], sys.argv[2], json.load(open(sys.argv[3], encoding='utf-8'))
zin = zipfile.ZipFile(src)
JP = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff]')
def fix(xml):
    def rep(m):
        t = m.group(2)
        return m.group(1) + (mp.get(t, t)) + m.group(3)
    xml = re.sub(r'(<a:t>)([^<]*)(</a:t>)', rep, xml)
    return xml.replace('lang="ja-JP"', 'lang="en-US"')
with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
    for it in zin.infolist():
        data = zin.read(it.filename)
        if it.filename.startswith('ppt/diagrams/') and it.filename.endswith('.xml'):
            x = data.decode('utf-8'); y = fix(x)
            left = [t for t in re.findall(r'<a:t>([^<]*)</a:t>', y) if JP.search(t)]
            if x != y or left: print(it.filename, 'left:', left)
            data = y.encode('utf-8')
        zout.writestr(it, data)
