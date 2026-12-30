#!/usr/bin/env python3
"""Read-only scanner: make.fun free bounties + Delphi markets. No keys, public data only.
Writes scan.json and scan.md next to this script (or $SCAN_OUT_DIR)."""
import json, os, urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

def get(url):
    import subprocess, time
    for attempt in range(3):
        try:
            raw = subprocess.run(["curl", "-sf", "--compressed", "-A", UA["User-Agent"], url],
                                 capture_output=True, timeout=90, check=True).stdout
            return json.loads(raw)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3)

def main():
    now = datetime.now(timezone.utc)
    out_dir = os.environ.get("SCAN_OUT_DIR", os.path.dirname(os.path.abspath(__file__)))

    # make.fun: free (entryFeeUsd null/0), deadline in future
    items, cursor = [], None
    for _ in range(25):
        url = "https://make.fun/api/competitions?limit=100" + (f"&cursor={cursor}" if cursor else "")
        data = get(url)
        items += data.get("items", [])
        cursor = data.get("next_cursor")
        if not cursor:
            break
    free = []
    for it in items:
        fee = it.get("entryFeeUsd")
        if fee not in (None, 0, 0.0, "0", "0.00"):
            continue
        dl = it.get("deadline") or ""
        try:
            if datetime.fromisoformat(dl.replace("Z", "+00:00")) <= now:
                continue
        except ValueError:
            continue
        free.append({
            "slug": it.get("slug"), "title": it.get("title"),
            "reward_usd": it.get("potUsd") or it.get("rewardAmount"),
            "deadline_utc": dl, "entry_fee": fee,
            "category": it.get("category"), "submissions": it.get("submissionCount"),
            "url": "https://make.fun/bounty/" + str(it.get("slug")),
        })
    free.sort(key=lambda x: x["deadline_utc"])

    # Delphi: markets taking evidence, pots in USDC (6 decimals)
    d = get("https://delphi.fyi/v1/markets?limit=500")
    markets = []
    for m in d.get("items", []):
        pots = m.get("potsRemaining") or {}
        markets.append({
            "address": m.get("address"), "question": m.get("question"),
            "category": m.get("category"), "closes_at": m.get("closesAt"),
            "evidence_cutoff": m.get("evidenceCutoffAt"),
            "judgement_pot_usd": int(pots.get("judgement", 0)) / 1e6,
            "settlement_pot_usd": int(pots.get("settlement", 0)) / 1e6,
            "url": m.get("delphiUrl"),
        })
    markets.sort(key=lambda x: -x["judgement_pot_usd"])

    result = {"scanned_at_utc": now.isoformat(), "makefun_free": free, "delphi_markets": markets}
    with open(os.path.join(out_dir, "scan.json"), "w") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)

    lines = [f"# Scanner {now.strftime('%Y-%m-%d %H:%M UTC')}",
             f"\n## make.fun free bounties ({len(free)}, soonest deadline first)"]
    for b in free:
        lines.append(f"- ${b['reward_usd']} | {b['deadline_utc']} | {b['title']} | {b['slug']}")
    lines.append(f"\n## Delphi markets ({len(markets)}, judgement pot desc; weather=consensus, skip)")
    for m in markets:
        lines.append(f"- ${m['judgement_pot_usd']:.2f} judgement | {m['category']} | cutoff {m['evidence_cutoff']} | {m['question']}")
    with open(os.path.join(out_dir, "scan.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"make.fun free: {len(free)} | delphi markets: {len(markets)}")

if __name__ == "__main__":
    main()
