# BOYZ N THE HOOD — Robinhood Block

A 2.5D isometric open-world game. Four Boyz, one block, ten missions, and a
city you can drive through, shoot up, and take over one district at a time.

Runs in a browser. No build step, no bundler, no framework — the whole game is
plain ES modules and a `<canvas>`, served exactly as the files sit in the repo.

```
npm --prefix server install
npm --prefix server start        # → http://localhost:3000
```

Not deployed anywhere yet. [DEPLOY.md](DEPLOY.md) is the note for when it is —
what is already on the VPS, the four things that will collide with it, and the
live player points that have to be carried over before the first deploy.

---

## The look

Everything is drawn to the same five rules, lifted from *A Link to the Past*
and applied to a night city instead of a fantasy overworld. They are not
decoration — they are why a 16×8 tile reads as a street and not a coloured
rectangle:

1. **Coloured outlines.** Every material is outlined in a very dark version of
   its *own* hue, never black. Black outlines flatten a palette; a dark-of-its-
   own-hue outline keeps the material reading as that material in shadow.
2. **Five-step ramps.** Outline / shadow / base / light / highlight, with a
   single consistent key light from the upper left, and at least one genuinely
   lit face on every solid.
3. **Big slabs.** Pavement grouts every *two* cells, not every cell, with a lit
   lip on the far side of each seam. Ground that is busy per-cell reads as
   noise and fights everything standing on it.
4. **Hard contact shadows.** Wherever ground meets a building it darkens
   sharply, and each block casts a soft quad to the south-east, scaled by its
   height. This is most of what makes the city look three-dimensional.
5. **One saturated accent pair.** The city is deliberately near-black and
   desaturated; all the saturation lives in the neon — turf borders, signage,
   headlights, muzzle flashes. When the ground starts competing with the neon,
   the look dies.

Consequences of rule 5 you can see in the code: traffic-signal *go* bars are
pale road markings rather than green, because green would read as a district
border; and the courier crate gets exactly one accent — gold strapping —
against the asphalt.

## The city

A 128×128 grid, roads on an 8-cell pitch, eleven gang districts, a coastline,
four Pay & Spray shops, three safehouses, nine landmarks. Districts are outlined
in their own gang's neon; taking one flips its border to Boyz lime, which is the
game's main progress signal.

Traffic drives in lanes and stops at signalled junctions. Pedestrians keep to
the pavement and cross deliberately. Six vehicle classes trade along different
axes — a sports car is fast and grippy but folds on the first serious impact; a
van is slow and clumsy but shrugs off a pursuit.

## Points, and why they are not cash

Two separate currencies, on purpose.

**Cash** is client-side, cosmetic, and used for resprays and respawns. Nothing
guards it because nothing depends on it.

**Points** are the intended basis for a later token distribution, so the client
is never trusted with a number. It posts an *event* — `mission 3 complete`,
`district jimothys taken` — and the server prices it from its own table and
appends to an immutable ledger keyed `(wallet, type, ref)`. That key makes every
award idempotent: a replayed request, a double-tap, or a retry after a dropped
connection all collapse to one row. Repeatable events are capped per wallet per
UTC day, because otherwise a bot parked in an alley out-earns every real player
and the whole distribution is worthless.

Identity is proven, not asserted. Play is anonymous by default (the client mints
a local `dev-…` scratch id), and linking a real wallet is sign-in-with-Ethereum:
the server issues a single-use nonce, the client signs it with `personal_sign`,
and the server recovers the signing address and compares. After that a session
token is the identity — **every earning call derives its wallet from the token
and ignores any wallet in the request body**, because a body field is just the
client asserting an address again. Anonymous points migrate onto the wallet once
on linking. Only verified wallets appear in a distribution; unverified balances
are reported separately rather than silently dropped, because a total that
quietly omits rows is how a distribution stops being auditable.

`GET /api/distribution` shows the split the ledger currently implies. It is
read-only and moves nothing.

## Controls

| | |
|---|---|
| **WASD** / arrows | move |
| **Shift** | run |
| **Space** / click | shoot (aims at the cursor) |
| **E** | enter or leave a car · start a mission at the Pump Lounge |
| **Q** / **1–4** | switch weapon |
| **M** / **Tab** | full map |
| **N** | sound on/off |
| **Esc** / **P** | pause — stats, mission board, leaderboard, wallet |

Touch controls (stick + fire) appear automatically on phones.

## Layout

```
web/                  the game — open index.html through the server, not file://
  index.html          shell, character select, touch HUD
  js/palette.js       every colour ramp in the game
  js/iso.js           the isometric projection and box/quad drawing
  js/city.js          the 128×128 grid, districts, roads, traffic signals
  js/sprites.js       people and vehicles
  js/entities.js      physics, vehicle classes, traffic and pedestrian AI
  js/missions.js      objective builders and the 10-mission campaign
  js/hustle.js        courier side jobs — the loop between missions
  js/audio.js         synthesised sound; no audio files anywhere
  js/game.js          main loop, camera, rendering, HUD
  js/api.js           the points client
  dev-vehicles.html   vehicle silhouette reference sheet (not linked in-game)
server/
  src/index.js        static host + API
  src/routes/boyz.js  points, ledger, wallet linking, distribution
  src/db/database.js  SQLite; the schema is created by the route module
```

## Development

`window.__boyz` exposes `world`, `campaign` and `hustle` in the browser console
for poking at a live game — that is what the Playwright playtests drive.

There is nothing to compile. Edit a file in `web/js/`, reload, and it runs.
