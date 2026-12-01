---
description: "Data-protection check of this machine's Permanence — disk encryption, cloud-synced folders, folder permissions, remotes, links out, encrypted backups, each stream's data-protection record, and whether git filter-repo is installed. Read-only. Trigger phrases: \"data protection check\", \"is my Permanence secure\", \"GDPR check\"."
---

# /perma-dp-check — are the basics in place?

Checks the technical measures data protection asks for around personal data, on this machine.

## How to run it

1. Run `~/permanence/runtime/perma-dp-check.sh` and show its output as it is: the ✅ / ⚠️ / ❌ / ❓
   marks and the "Fix:" lines are the point.
2. **Don't fix anything unasked.** Several fixes are machine settings (FileVault, folder permissions)
   or change the owner's data (adding records to PROJECT.md files). Offer, explain what each does, and
   act only on a yes.
3. If they ask to add the data-protection records, ask per stream which line applies — never guess
   whether a stream holds third-party personal data:
   - `Data protection: no third-party personal data.`
   - `Data protection: client personal data; authorised YYYY-MM-DD by <role>; basis: <contract or DPA>.`
4. Repeat the closing line of the output in your own words: these are technical measures, not legal
   advice; whether a stream's personal data belongs in Permanence at all is for whoever owns data
   protection for that work.

If `~/permanence` is missing, say so plainly.
