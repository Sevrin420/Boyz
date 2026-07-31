#!/usr/bin/env python3
"""Bundle the BOYZ ES modules into one self-contained HTML file.

Real module semantics, not concatenation: each module keeps its own scope and
its exports are handed to importers explicitly. Concatenating would break on
the first name collision, and there is one — audio.js exports `sfx` while
game.js declares its own `function sfx`, so a flat merge silently loses the
audio implementation and the game runs mute.
"""
import re, sys, pathlib, json

SRC = pathlib.Path(__file__).resolve().parent.parent / 'web'
DEMO = pathlib.Path(__file__).resolve().parent
ORDER = ['palette', 'iso', 'api', 'audio', 'city', 'sprites',
         'entities', 'hustle', 'missions', 'game']

IMPORT_RE = re.compile(
    r"^import\s+(?:\{(?P<named>[^}]*)\}|(?P<ns>[\w$]+))\s+from\s+'\./(?P<mod>[\w.]+)\.js';",
    re.M | re.S)


def split_top(s):
    """Split on commas that are not nested inside (), [] or {}."""
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur); cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out if x.strip()]


def parse(mod, text):
    imports, exports = [], []

    for m in IMPORT_RE.finditer(text):
        names = []
        if m.group('named'):
            for part in split_top(m.group('named')):
                part = ' '.join(part.split())
                if ' as ' in part:
                    imported, local = part.split(' as ')
                else:
                    imported = local = part
                names.append((imported.strip(), local.strip()))
        imports.append({'mod': m.group('mod'), 'names': names})
    body = IMPORT_RE.sub('', text)

    # `export { A, B as C };`
    for m in re.finditer(r'^export\s*\{([^}]*)\}\s*;', body, re.M):
        for part in split_top(m.group(1)):
            part = ' '.join(part.split())
            local, name = (part.split(' as ') if ' as ' in part else (part, part))
            exports.append((name.strip(), local.strip()))
    body = re.sub(r'^export\s*\{[^}]*\}\s*;\s*$', '', body, flags=re.M)

    # `export function|class|const|let|var ...`
    for m in re.finditer(r'^export\s+(async\s+)?function\s*\*?\s*([\w$]+)', body, re.M):
        exports.append((m.group(2), m.group(2)))
    for m in re.finditer(r'^export\s+class\s+([\w$]+)', body, re.M):
        exports.append((m.group(1), m.group(1)))
    for m in re.finditer(r'^export\s+(?:const|let|var)\s+(.*)$', body, re.M):
        # one line can declare several: `export const CW = 128, CH = 128;`
        for decl in split_top(m.group(1)):
            name = re.match(r'\s*([\w$]+)', decl)
            if name:
                exports.append((name.group(1), name.group(1)))

    body = re.sub(r'^export\s+', '', body, flags=re.M)
    # de-dup, keep order
    seen, uniq = set(), []
    for n, l in exports:
        if n not in seen:
            seen.add(n); uniq.append((n, l))
    return imports, uniq, body.strip()


mods, failed = {}, []
for name in ORDER:
    path = SRC / 'js' / f'{name}.js'
    src = path.read_text()
    if name == 'api':
        src = (DEMO / 'api.offline.js').read_text()
    imports, exports, body = parse(name, src)
    mods[name] = {'imports': imports, 'exports': exports, 'body': body}

# Verify: every imported name must actually be exported by its source module.
for name, m in mods.items():
    for imp in m['imports']:
        have = {n for n, _ in mods[imp['mod']]['exports']}
        for imported, local in imp['names']:
            if imported not in have:
                failed.append(f'{name}.js imports `{imported}` from {imp["mod"]}.js, '
                              f'which does not export it')
if failed:
    print('\n'.join(failed), file=sys.stderr)
    sys.exit(1)

parts = ['const __M = {};']
for name in ORDER:
    m = mods[name]
    lines = [f'__M["{name}"] = (function () {{']
    for imp in m['imports']:
        pairs = ', '.join(f'{i}: {l}' if i != l else i for i, l in imp['names'])
        lines.append(f'  const {{ {pairs} }} = __M["{imp["mod"]}"];')
    lines.append(m['body'])
    ret = ', '.join(f'{n}: {l}' if n != l else n for n, l in m['exports'])
    lines.append(f'  return {{ {ret} }};')
    lines.append('})();')
    parts.append('\n'.join(lines))

bundle = '\n\n'.join(parts)

# The demo has no server, so the UI must not claim one. Each substitution is
# asserted: if game.js is reworded later this fails loudly rather than shipping
# a build that quietly lies about where the points live.
DEMO_TEXT = [
    ("'POINTS (server)'", "'POINTS (local)'"),
    ("'not linked — [L]'", "'local to this browser'"),
    ("'← →  tabs    ↑ ↓  select    ENTER  start    L  wallet    ESC  close'",
     "'← →  tabs    ↑ ↓  select    ENTER  start    ESC  close'"),
    ("'Points are held by the server and are the basis for any future token distribution. "
     "This is an anonymous account — press L to link a wallet by signature and carry these "
     "points over. Unlinked accounts are not payable.'",
     "'Demo build. Points are kept in this browser only and are worth nothing — in the real "
     "game the server prices every event and owns the ledger, which is what makes a payout "
     "auditable. Everything else here is the real game.'"),
]
for old, new in DEMO_TEXT:
    assert old in bundle, f'demo substitution no longer matches: {old[:60]}'
    bundle = bundle.replace(old, new)

html = (SRC / 'index.html').read_text()
css = (SRC / 'styles.css').read_text()
extra = (DEMO / 'extra.css').read_text()

body = re.search(r'<body>(.*)</body>', html, re.S).group(1)
body = body.replace('<script type="module" src="js/game.js"></script>', '')
body = re.sub(r'<div id="select">', '<div id="select">', body)

# the honest note about this build, in the shell's own voice and classes
note = ('<p class="hint offline">DEMO BUILD — no server, so points and the '
        'leaderboard are local to this tab and nothing is paid out. '
        'Everything else is the real game.</p>')
body = body.replace('</div>\n\n<canvas', note + '</div>\n\n<canvas')

out = f"""<title>BOYZ N THE HOOD — Robinhood Block</title>
<style>
{css}
{extra}
</style>
{body}
<script type="module">
{bundle}
</script>
"""
pathlib.Path(sys.argv[1]).write_text(out)
print(f'wrote {sys.argv[1]}  ({len(out)/1024:.0f} KB)')
for name in ORDER:
    print(f'  {name:10s} {len(mods[name]["exports"]):3d} exports')
