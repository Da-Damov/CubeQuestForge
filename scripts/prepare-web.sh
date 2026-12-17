#!/usr/bin/env bash
set -euo pipefail
export PYTHONIOENCODING=utf-8  
cd "$(dirname "$0")/.."

SRC="reference/questforge-desktop.html"
[ "${QF_TARGET:-}" = "android" ] && SRC="reference/questforge-mobile.html"
mkdir -p dist

python3 - "$SRC" <<'PY'
import json, re, sys, pathlib

src = pathlib.Path(sys.argv[1])
html = src.read_text(encoding='utf-8')
D = pathlib.Path('data')

def rows(name):
    p = D/'dictionaries'/name
    if not p.exists(): return None
    raw = json.loads(p.read_text(encoding='utf-8'))
    tr = lambda s: s.strip() if isinstance(s, str) else s
    return [{tr(k): tr(v) for k, v in r.items()} for r in raw.get('rows', [])]

def names(rs): return [r['Системное имя'] for r in rs if r.get('Системное имя')]
def pairs(rs): return [[r['Системное имя'], r.get('Русский перевод', r['Системное имя'])] for r in rs if r.get('Системное имя')]
J = lambda v: json.dumps(v, ensure_ascii=False)

# ── реестр ──
reg = D/'registry.xml'
if reg.exists():
    body = reg.read_text(encoding='utf-8').rstrip()
    new = 'const REGISTRY_XML=`' + body + '`;'
    m = re.search(r'/\*QF-REGISTRY-BEGIN\*/[\s\S]*?/\*QF-REGISTRY-END\*/', html)
    if m:
        html = html[:m.start()] + '/*QF-REGISTRY-BEGIN*/\n' + new + '\n/*QF-REGISTRY-END*/' + html[m.end():]
        print('  ✓ REGISTRY_XML (маркеры)')
    else:
        html2 = re.sub(r'const REGISTRY_XML=`[\s\S]*?`;', lambda _: new, html, count=1)
        assert html2 != html, 'REGISTRY_XML не найден и маркеров нет'
        html = html2
        print('  ✓ REGISTRY_XML (regex-фолбэк)')

# ── словари ──
consts = {}
for file, const, fn in [
    ('items.json',       'ITEMS',   names),
    ('mobs.json',        'MOBS',    names),
    ('npcs.json',        'NPC',     pairs),
    ('colors_text.json', 'COLORS',  names),
    ('ui_ids.json',      'UIIDS',   names),
]:
    rs = rows(file)
    if rs is not None: consts[const] = J(fn(rs))

allr = []
for f in ['recipes_all.json','recipes_table.json','recipes_furnace.json','recipes_cauldron.json']:
    rs = rows(f)
    if rs: allr += names(rs)
if allr: consts['RECIPES'] = J(sorted(set(allr)))

rs = rows('sprites.json')
if rs:
    atl = {}
    for r in rs: atl.setdefault(r.get('Атлас','GUI'), []).append(r['Системное имя'])
    consts['SPRITES'] = J(atl)

m = re.search(r'/\*QF-DATA-BEGIN\*/[\s\S]*?/\*QF-DATA-END\*/', html)
if m:
    old = m.group(0)
    keep = {}
    for ln in old.splitlines():
        mm = re.match(r'\s*const (\w+)=', ln)
        if mm and mm.group(1) not in consts:
            keep[mm.group(1)] = ln.strip()
    lines = [f'const {k}={v};' for k, v in consts.items()] + list(keep.values())
    html = html[:m.start()] + '/*QF-DATA-BEGIN*/\n' + '\n'.join(lines) + '\n/*QF-DATA-END*/' + html[m.end():]
    msg = '  ✓ словари (маркеры): ' + ', '.join(consts)
    if keep: msg += ' | без словаря оставлены как в HTML: ' + ', '.join(keep)
    print(msg)
else:
    for k, v in consts.items():
        pat = re.compile(r'^const %s=.*?;$' % re.escape(k), re.M)
        if not pat.search(html):
            print(f'  ! константа {k} не найдена и маркеров нет — пропуск')
            continue
        html = pat.sub(lambda mm: f'const {k}={v};', html, count=1)
    print('  ✓ словари (regex-фолбэк): ' + ', '.join(consts))

html = html.replace('</body>', '<script src="./bridge.js"></script>\n</body>')
pathlib.Path('dist/index.html').write_text(html, encoding='utf-8')
print('dist/index.html ←', src.name)
PY

cp web/bridge.js dist/bridge.js
