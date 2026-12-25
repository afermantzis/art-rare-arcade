# Poké TCG Tracker

A tracker for Japanese Art Rare and Special Art Rare cards. Ticks stay in each viewer's own browser.

`build.py` pulls data from tcgcsv.com and fills `template.html`. GitHub Actions runs it daily and publishes to Pages.
If the source data looks incomplete, the build stops and the last good page stays online. `python test_build.py` tests this.
Card images load from TCGplayer and belong to their owners. Unofficial fan page for personal use.
