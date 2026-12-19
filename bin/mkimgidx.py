#!/usr/bin/python3

import html
import os
import re
from urllib.parse import quote

def atoi(text):
    return int(text) if text.isdigit() else text

def natural_keys(text):
    return [ atoi(c) for c in re.split(r'(\d+)', text) ]

header1 = '''<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <link rel="icon" type="image/png" sizes="16x16"  href="/favicons/favicon.ico">
</head>
<style>
  .container ul {
    display: grid;
    grid-template-columns: repeat('''

header2 = ''', 100%);
    scroll-snap-type: x mandatory;
    overflow-x: auto;
}

.container ul li {
    display: flex;
    justify-content: center;
    align-items: center;
    width: 100%;
    list-style: none;
    scroll-snap-align: start;
}
</style>
<body>
  <div class="container">
    <ul>'''

footer = '''    </ul>
  </div>
</body>
</html>
'''

types = ('.jpg', '.jpeg', '.png')

files = sorted(f for f in os.listdir('.')
               if not f.startswith('.') and f.lower().endswith(types))
files = sorted(files, key=natural_keys)

print(header1 + str(len(files)) + header2)
for f in files:
    # "./" keeps a name containing ":" from being read as a URL scheme.
    url = html.escape('./' + quote(f))
    print('        <li><a href="{}"><img src="{}" width="100%"></a></li>'.format(url, url))
print(footer)
