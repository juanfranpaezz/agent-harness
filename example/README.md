# Example project

Everything here is invented. "Example Co" is a fictional company whose agents draft service notices
(planned maintenance) for a person to approve. All addresses use `example.com` / `example.org`.

- `rules/` · the single source of rules, before its first version is sealed
- `drafts/batch-good.json` · three notices that pass preflight
- `drafts/batch-bad.json` · five notices, four of which break a rule each in a different way
- `deliverables/builder-notes.md` · an internal work product that breaks two rules
- `quickstart.sh` · copies this folder to a temporary git repo and walks through the whole harness
