// Points — offline stand-in for the demo build.
//
// The real api.js talks to a server that prices every event and holds the
// ledger. A single-file build has no server, so rather than let every call
// fail silently and leave the HUD showing a number that means nothing, this
// keeps an honest local tally and says so in the UI.
//
// The interface is identical to the real client, so game.js is unchanged and
// the two can be swapped at build time. Nothing here can be redeemed for
// anything — that is the whole point of the server owning the ledger.

const KEY = 'boyz_demo_points';

function walletId() {
  let id = localStorage.getItem('boyz_wallet');
  if (!id) {
    id = 'demo-' + Math.random().toString(36).slice(2, 10);
    localStorage.setItem('boyz_wallet', id);
  }
  return id;
}
export const getWalletId = walletId;

function load() {
  try { return JSON.parse(localStorage.getItem(KEY) || '{"points":0,"ledger":[]}'); }
  catch { return { points: 0, ledger: [] }; }
}
function save(s) { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* ignore */ } }

// The same price list the server uses, so the demo's numbers match a real run.
const VALUES = {
  mission: { 1: 250, 2: 400, 3: 600, 4: 700, 5: 1000, 6: 1200, 7: 1400, 8: 2000, 9: 2400, 10: 5000 },
  district: 750, firstblood: 100, rampage: 120, carjack: 15,
  escape: 90, delivery: 60, survive: 45,
};
const valueFor = (type, ref) =>
  (type === 'mission' ? VALUES.mission[Number(ref)] : VALUES[type]) || 0;

export const api = {
  register: async (name) => ({ wallet: walletId(), name, ...load() }),
  profile: async () => {
    const s = load();
    return { wallet: walletId(), name: 'You', points: s.points, ledger: s.ledger, verified: 0 };
  },
  event: async (type, ref) => {
    const s = load();
    // Same idempotency rule as the server: one row per (type, ref).
    if (s.ledger.some((l) => l.type === type && l.ref === ref)) {
      return { duplicate: true, awarded: 0, points: s.points };
    }
    const pts = valueFor(type, ref);
    s.ledger.unshift({ type, ref, points: pts, created_at: new Date().toISOString() });
    s.ledger = s.ledger.slice(0, 50);
    s.points += pts;
    save(s);
    return { duplicate: false, awarded: pts, points: s.points };
  },
  save: async () => ({ ok: true }),
  leaderboard: async () => {
    const s = load();
    return s.points ? [{ name: 'You (this browser)', points: s.points, verified: 0 }] : [];
  },
};

export async function sendEvent(type, ref) { await api.event(type, ref); }
export async function flush() { return true; }

export function isLinked() { return false; }
export async function linkWallet() {
  throw new Error('Demo build — no server to verify against');
}
export async function unlinkWallet() { /* nothing to unlink */ }
