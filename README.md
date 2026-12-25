# Poké TCG Tracker: Illustrator

A tracker for Japanese Art Rare and Special Art Rare cards, plus illustration-style promos. Ticks stay in each viewer's own browser.

`build.py` pulls data from tcgcsv.com and fills `template.html`. GitHub Actions runs it daily and publishes to Pages.
GitHub stops daily runs after 60 days with no commits, so the workflow updates `keepalive.txt` when the last commit is 30 days old.
`dex.txt` lists the Pokémon names in National Dex order, for the Dex tab. Add new Pokémon at the end.
The promos are a hand-picked list of product IDs (`PROMOS` in `build.py`). Add new ones there.
If the source data looks incomplete, the build stops and the last good page stays online. `python test_build.py` tests this, and `node test_marks.mjs` tests that saved marks survive.
Card images load from TCGplayer and belong to their owners. Unofficial fan page for personal use.
