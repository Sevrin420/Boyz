# Deploying

Nothing here is wired up yet — this is the note for when it is.

The game runs anywhere Node 20+ does: `npm --prefix server ci --omit=dev` then
`npm --prefix server start`. There is no build step, so `web/` ships as-is.
Everything below is about one specific target: the VPS that already serves
Aeterna at `membersonly.cc`, which BOYZ used to share and no longer does.

---

## What is already on that box

Worth knowing before adding anything, because most of the work is not
colliding with it:

| | |
|---|---|
| Aeterna's app | `/opt/aeterna-server`, systemd unit `aeterna-server`, port **3000** |
| Aeterna's frontend | `/opt/web` — it must be a *sibling* of the server dir, because that server resolves its static root as `../../web` |
| TLS / routing | Caddy, `/etc/caddy/Caddyfile`, terminating `membersonly.cc` and reverse-proxying `localhost:3000` |
| Deploy trigger | `.github/workflows/deploy-server.yml` in the Aeterna repo, on every push to `main` |
| Ports 80/443 | already open; Caddy holds a working Let's Encrypt cert |

## Four things that will bite

**1. Aeterna's deploy overwrites the whole Caddyfile.** Its workflow does

```sh
printf "%s\n" "membersonly.cc {" ... > /etc/caddy/Caddyfile
```

— a truncating write, every run. A BOYZ site block added by hand survives
until the next Aeterna push and then silently vanishes, taking the site with
it. **This has to be fixed in the Aeterna repo first**, not worked around
here: add an import line to that `printf` and let each app own a fragment.

```sh
printf "%s\n" "import /etc/caddy/conf.d/*.caddy" "membersonly.cc {" \
  "    encode gzip" "    reverse_proxy localhost:3000" "}" > /etc/caddy/Caddyfile
mkdir -p /etc/caddy/conf.d
```

BOYZ then writes only `/etc/caddy/conf.d/boyz.caddy` and the two deploys stop
fighting over one file.

**2. There are two Node installs, and better-sqlite3 is native.**
`/usr/bin/node` is v18 (ABI 109); `/usr/local/bin/node` is v22 (ABI 127). An
SSH session and `npm ci` both resolve to the v22 one, so a systemd unit
pointing at `/usr/bin/node` will crash-loop on an ABI mismatch the moment it
loads the database. Aeterna hit exactly this. Point `ExecStart` at
`/usr/local/bin/node`.

**3. Do not deploy the server to `/opt/boyz-server`.** Its static root
resolves as `../../web` relative to `src/`, so a server at
`/opt/boyz-server/src` would look in **`/opt/web`** — Aeterna's frontend. Use a
parent directory that holds both:

```
/opt/boyz/server/     ← rsync server/ here
/opt/boyz/web/        ← rsync web/ here
```

which resolves correctly with no configuration. (`WEB_ROOT` exists as an
override if some other layout is ever needed, but this one needs nothing.)

**4. Port 3000 is taken.** Use `PORT=3001`; Caddy is what the public sees.

## Choose a hostname

Either works. The client derives its API base from `location`, so both are
supported with no code change.

- **Subdomain — `boyz.membersonly.cc`.** Cleaner. Needs one DNS **A record**
  pointing at the VPS, and Caddy will fetch a cert for it automatically on
  first request.
- **Path prefix — `membersonly.cc/boyz/`.** No DNS change. Needs
  `handle_path /boyz/*` in the Caddy block so the prefix is stripped before it
  reaches the app.

The rest of this note assumes the subdomain.

---

## One-time setup on the box

```sh
mkdir -p /opt/boyz/server /opt/boyz/web /opt/boyz/data

cat > /etc/systemd/system/boyz-server.service <<'UNIT'
[Unit]
Description=BOYZ N THE HOOD server
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/boyz/server
# v22, matching what `npm ci` builds better-sqlite3 against — see note 2
ExecStart=/usr/local/bin/node src/index.js
Environment=PORT=3001
Environment=HOST=127.0.0.1
Environment=DATABASE_PATH=/opt/boyz/data/boyz.db
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable boyz-server
```

And the Caddy fragment (after the Aeterna-side import fix in note 1):

```sh
mkdir -p /etc/caddy/conf.d
printf "%s\n" "boyz.membersonly.cc {" "    encode gzip" \
  "    reverse_proxy localhost:3001" "}" > /etc/caddy/conf.d/boyz.caddy
systemctl reload caddy
```

## Repository secrets

The deploy workflow needs three secrets on **this** repo — they currently
exist only on Aeterna and are not shared between repositories:

`VPS_HOST` · `VPS_USER` · `VPS_SSH_KEY`

## The workflow

Deliberately **not** committed to `.github/workflows/` — a file there would
fire on the next push and deploy this repo, which is not wanted yet. Move it
into place when you actually want pushes to ship.

```yaml
name: Deploy BOYZ

on:
  push:
    branches: [main]
  workflow_dispatch: {}

concurrency:
  group: deploy-boyz
  cancel-in-progress: false

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up SSH
        run: |
          mkdir -p ~/.ssh
          echo "${{ secrets.VPS_SSH_KEY }}" > ~/.ssh/deploy_key
          chmod 600 ~/.ssh/deploy_key
          ssh-keyscan -H "${{ secrets.VPS_HOST }}" >> ~/.ssh/known_hosts

      # data/ and .env are excluded from --delete: the database and the
      # environment live on the box and must survive every deploy.
      - name: Sync server
        run: |
          rsync -az --delete \
            --exclude node_modules --exclude data --exclude .env \
            -e "ssh -i ~/.ssh/deploy_key" \
            server/ "${{ secrets.VPS_USER }}@${{ secrets.VPS_HOST }}:/opt/boyz/server/"

      - name: Sync web
        run: |
          rsync -az --delete \
            -e "ssh -i ~/.ssh/deploy_key" \
            web/ "${{ secrets.VPS_USER }}@${{ secrets.VPS_HOST }}:/opt/boyz/web/"

      - name: Install and restart
        run: |
          ssh -i ~/.ssh/deploy_key "${{ secrets.VPS_USER }}@${{ secrets.VPS_HOST }}" '
            set -e
            cd /opt/boyz/server
            rm -rf node_modules
            npm ci --omit=dev
            systemctl restart boyz-server
            sleep 1
            systemctl --no-pager status boyz-server
          '

      # Fails the job on a bad deploy. Aeterna's equivalent only warns, which
      # means a green tick there does not prove the site is up — do not copy
      # that behaviour.
      - name: Verify
        run: |
          for i in 1 2 3 4 5 6; do
            code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 \
              "https://boyz.membersonly.cc/health" || echo 000)
            echo "attempt $i -> $code"
            [ "$code" = "200" ] && exit 0
            sleep 10
          done
          echo "::error::BOYZ did not come up"
          exit 1
```

---

## Before the first deploy: the existing points

There are live player balances that do **not** exist in this repo.

BOYZ used to share Aeterna's SQLite file, and the `boyz_players`,
`boyz_ledger` and `boyz_saves` tables are still sitting in it on the VPS.
Nothing reads them any more, and a fresh deploy here starts an empty database
at `/opt/boyz/data/boyz.db` — so anyone who earned points before the split
loses them unless the tables are carried over first.

Confirm where Aeterna's database actually is first — the path below is the
default (`./data/aeterna.db` relative to its working directory) but the unit
may set `DATABASE_PATH`:

```sh
systemctl show aeterna-server -p Environment -p WorkingDirectory

# on the VPS, before starting boyz-server for the first time
sqlite3 /opt/aeterna-server/data/aeterna.db \
  ".dump boyz_players boyz_ledger boyz_saves" > /root/boyz-carryover.sql
mkdir -p /opt/boyz/data
sqlite3 /opt/boyz/data/boyz.db < /root/boyz-carryover.sql
```

Do this **before** the service first runs, or `initBoyzSchema()` will have
created empty tables and the dump's `CREATE TABLE` statements will fail. The
ledger's `UNIQUE (wallet, type, ref)` key means re-importing is safe if it is
ever run twice.

Note also that every carried-over account will be `verified = 0` — the
`verified` column and the wallet-linking flow were added after those rows were
written. Those players keep their points and can link a wallet to claim them,
but they will not appear in a distribution until they do. That is the intended
behaviour, not a migration bug.

## Checks after deploying

```sh
curl -s https://boyz.membersonly.cc/health          # {"status":"ok","service":"boyz"}
curl -s https://boyz.membersonly.cc/api/leaderboard # [] on a fresh database
curl -sI https://boyz.membersonly.cc/ | head -1     # 200
```

Then open the site and check the character select renders — a 200 on `/`
proves Fastify is serving static files, not that the game boots.
