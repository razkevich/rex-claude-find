#!/usr/bin/env python3
"""Write a fictional cache for screenshots: REX_CLAUDE_FIND_DEMO=<dir> bin/rex-claude-find"""
import json
import os
import sys
import time

TABS = [
    ("PG_MIGRATION", "billing-db", 3, [
        ("user", "can we move the invoices table to the new cluster without downtime?"),
        ("assistant", "Yes, with logical replication. The plan:\n\n"
         "1. Create a publication for `invoices` on the old cluster.\n"
         "2. Subscribe from the new cluster and let it catch up.\n"
         "3. Switch writes during a short read-only window.\n\n"
         "| Step | Downtime | Rollback |\n|---|---|---|\n"
         "| Replicate | none | drop subscription |\n"
         "| Cutover | ~30 s read-only | point the app back |\n\n"
         "The **migration** itself never locks the table."),
        ("user", "how long will the initial copy take?"),
        ("assistant", "About 40 minutes for 180 GB at the rate the dry run showed. "
         "I'll watch `pg_stat_subscription` and tell you when the lag reaches zero:\n\n"
         "```sql\nSELECT subname, received_lsn, latest_end_lsn\nFROM pg_stat_subscription;\n```"),
    ]),
    ("FLAKY_CI", "web-app", 12, [
        ("user", "the e2e suite fails about one run in five, find out why"),
        ("assistant", "The failures all come from `checkout.spec.ts`. It waits a fixed 2 s for the payment iframe, "
         "and on the shared runner cluster the iframe takes up to 3.5 s.\n\n"
         "- Replace the sleep with a wait for the iframe's `load` event.\n"
         "- Keep the database migration step out of the timed section."),
    ]),
    ("RATE_LIMITS", "api-gateway", 45, [
        ("user", "what limits do we apply per API key today?"),
        ("assistant", "| Tier | Requests/min | Burst |\n|---|---|---|\n| Free | 60 | 20 |\n| Pro | 600 | 200 |\n"
         "| Enterprise | 6,000 | 2,000 |\n\nLimits are enforced in the gateway cluster, not in each service."),
    ]),
    ("✳ RELEASE_NOTES", "mobile-app", 90, [
        ("user", "draft the release notes for 4.2"),
        ("assistant", "## 4.2\n\n- Offline mode for saved articles\n- Faster startup on older phones\n"
         "- Fixed: notifications arriving twice after a data migration"),
    ]),
    ("ONBOARDING", "docs-site", 300, [
        ("user", "rewrite the local setup guide so it works on a clean laptop"),
        ("assistant", "Rewritten. The guide now installs everything with one `make setup`, "
         "and the database migration runs automatically on first start."),
    ]),
    ("CACHE_KEYS", "api-gateway", 1500, [
        ("user", "why do some users see stale profiles?"),
        ("assistant", "Profile cache keys in the Redis cluster don't include the schema version, so after the last migration "
         "old entries kept being served until they expired."),
    ]),
]


def main(out):
    os.makedirs(out, exist_ok=True)
    now = time.time()
    rows = []
    for i, (title, session, age_min, msgs) in enumerate(TABS):
        sid = f"00000000-0000-4000-8000-{i:012d}"
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - age_min * 60))
        items = [{"role": r, "ts": stamp, "text": t} for r, t in msgs]
        with open(os.path.join(out, sid + ".msgs.json"), "w") as f:
            json.dump(items, f)
        txt = os.path.join(out, sid + ".txt")
        with open(txt, "w") as f:
            f.write("\n".join(t for _, t in msgs) + "\n")
        with open(os.path.join(out, sid + ".title"), "w") as f:
            f.write(title)
        rows.append({
            "block_id": f"block:demo-{i}", "window_id": f"window:demo-{i}", "session_id": f"session:demo-{i}",
            "session_label": session, "title": title, "claude_session": sid, "txt": txt,
            "mtime": now - age_min * 60,
        })
    with open(os.path.join(out, "index.json"), "w") as f:
        json.dump(rows, f)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "demo-cache")
