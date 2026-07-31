# Single-file demo build

Bundles the whole game into one self-contained HTML file that runs with no
server and no network — for sharing a playable link, or for anywhere a static
file is all you can deploy.

```
python3 demo/bundle.py boyz-demo.html
```

## Why a bundler and not `cat *.js`

Concatenating the modules breaks this codebase specifically: `audio.js` exports
`sfx` and `game.js` declares its own `function sfx`. In a flat merge the second
declaration wins, the audio implementation is silently lost, and the game runs
mute with no error anywhere. So each module is wrapped in its own scope and
hands its exports to importers explicitly, the same way the browser does it.

The bundler verifies every imported name is actually exported by its source
module before it writes anything, so a rename that would break the real build
fails here too instead of shipping.

## What differs from the real game

`api.offline.js` replaces `js/api.js`. It keeps the same interface and the same
price list, and applies the same one-row-per-`(type, ref)` idempotency rule, but
the total lives in `localStorage` and is worth nothing — there is no server to
price events or own a ledger, which is the entire basis of a payout being
auditable.

Because that changes what the numbers mean, the bundler also rewrites the three
strings in the pause menu that would otherwise claim a server. Each rewrite is
asserted against the current source: reword those lines in `game.js` and the
build fails loudly rather than producing a demo that lies about where the points
live.

`extra.css` adds only what the single-file context needs — the note on the
character-select screen, a focus ring, and a reduced-motion guard.
