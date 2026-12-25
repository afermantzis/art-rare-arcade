"""Builds pokemon-tracker.html: Japanese Art Rare and Special Art Rare cards.
Data: tcgcsv.com (TCGplayer Japan). Prices: USD market price converted to AUD.
Run again any time for fresh prices; ticks are kept in the browser."""
import argparse, datetime, json, os, pathlib, re, sys, time, unicodedata, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
BASE = os.environ.get("TCG_BASE", "https://tcgcsv.com/tcgplayer/85")  # 85 = Pokemon Japan
FX = os.environ.get("FX_URL", "https://api.frankfurter.dev/v1/latest?base=USD&symbols=AUD")
RARITY = {"art rare": "AR", "illustration rare": "AR", "ar": "AR",
          "special art rare": "SAR", "special illustration rare": "SAR", "sar": "SAR"}
# Illustration-style promos, picked by eye because the source does not mark them. Add new ones by product ID.
PROMOS = [587758, 587805, 587806, 587856, 587891, 650395, 656026, 587925, 615009, 648603, 644687, 643120,  # SV-P
          *range(723625, 723652), 725389, 725390]  # M-P: 30th Celebration starters 101-127, Pikachu ex 131 and 132
RARITY_FIX = {567749: "SAR",  # Iono 350/190 (SV4a): the source has no rarity for it
              **dict.fromkeys(PROMOS, "PROMO")}
MIN_SETS, MIN_CARDS = 40, 890  # counts on 2026-12-25; they only grow, so fewer means missing data


def words(name):
    plain = unicodedata.normalize("NFKD", name.replace("-", " ")).lower()
    return " " + " ".join(re.sub(r"[^a-z0-9♀♂ ]", "", plain).split()) + " "


DEX = (HERE / "dex.txt").read_text(encoding="utf-8").split("\n")[:-1]  # line number = National Dex number
DEX_WORDS = {words(n): i for i, n in enumerate(DEX, 1)}


def dex(card):
    """National Dex number, or 0 for a trainer card. The longest name wins, so Porygon-Z is not Porygon."""
    card = words(card.split(" - ")[0])
    return DEX_WORDS.get(max((n for n in DEX_WORDS if n in card), key=len, default=""), 0)


def get(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jp-art-tracker/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            if data.get("success") is False:
                raise ValueError(data.get("errors"))
            return data
        except Exception as e:
            if attempt == 2:
                raise RuntimeError(f"Could not load {url}: {e}")
            time.sleep(2 * (attempt + 1))


def pack_art(products):
    sealed = [p for p in products if not any(e["name"] in ("Number", "Rarity") for e in p.get("extendedData") or [])]
    for want in ("booster pack", "booster box"):
        hits = [p for p in sealed if want in p["name"].lower() and p.get("imageUrl")
                and not any(w in p["name"].lower() for w in ("case", "bundle", "set of"))]
        if hits:
            return min(hits, key=lambda p: len(p["name"]))["imageUrl"]
    return None


def price(rows, rate):
    for field in ("marketPrice", "midPrice"):
        for r in rows:
            if r.get(field):
                return round(r[field] * rate, 2), field == "midPrice"
    return None, False


def check(cards, sets, rate):
    """Stop before publishing when the source data looks incomplete."""
    if not 0.5 < rate < 5:
        sys.exit(f"Exchange rate looks wrong: {rate}")
    if len(sets) < MIN_SETS or len(cards) < MIN_CARDS:
        sys.exit(f"Data is incomplete: {len(sets)} sets, {len(cards)} cards")
    if sum(c["p"] is None for c in cards) > len(cards) / 5:
        sys.exit("Data is incomplete: too many cards have no price")


def report(sets, cards, seen, failed, rate):
    """Build summary as GitHub notices, readable from the run's page."""
    def status(url):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                return str(r.status)
        except Exception as e:
            return str(getattr(e, "code", type(e).__name__))

    def note(title, text):
        print(f"::notice title={title}::{text}")

    note("Totals", f"{len(sets)} sets, {sum(c['r'] == 'AR' for c in cards)} AR, {sum(c['r'] == 'SAR' for c in cards)} SAR, "
         f"{sum(c['r'] == 'PROMO' for c in cards)} of {len(PROMOS)} promos, "
         f"{sum(c['p'] is None for c in cards)} no price, {sum(c['ask'] for c in cards)} asking price, rate {rate}, {len(failed)} failed")
    note("Cards with no Pokemon (trainers)", ", ".join(sorted({c["n"].split(" - ")[0] for c in cards if not c["d"]})))
    note("Rarities", ", ".join(sorted(seen)))
    note("Sets", "; ".join(f"{s['name']} {len(s['cards'])}{'' if s['pack'] else ' NOPACK'}" for s in sets))
    top = sorted((c for c in cards if c["p"]), key=lambda c: -c["p"])[:5]
    note("Top cards", "; ".join(f"{c['n']} {c['r']} A${c['p']}" for c in top))
    urls = [c["img"] for c in cards[:3] + cards[-3:]]
    note("Card images", " ".join(f"{status(u)}/{status(u.replace('_200w.', '_400w.'))}" for u in urls))
    note("Pack images", " ".join(status(s["pack"]) for s in [s for s in sets if s["pack"]][:6]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, help="AUD per 1 USD, if the live rate cannot load")
    args = ap.parse_args()
    try:
        rate = args.rate or get(FX)["rates"]["AUD"]
    except Exception as e:
        sys.exit(f"{e}\nRun again with --rate, for example: python build.py --rate <AUD per USD>")

    sets, seen, failed = [], set(), []
    groups = get(BASE + "/groups")["results"]
    for i, g in enumerate(groups, 1):
        print(f"\r{i}/{len(groups)} sets checked", end="", flush=True)
        try:
            products = get(f"{BASE}/{g['groupId']}/products")["results"]
            cards = []
            for p in products:
                ext = {e["name"]: e["value"] or "" for e in p.get("extendedData") or []}
                if "Rarity" in ext:
                    seen.add(ext["Rarity"])
                rarity = RARITY_FIX.get(p["productId"]) or RARITY.get(ext.get("Rarity", "").strip().lower())
                if rarity and "(jumbo)" not in p["name"].lower():
                    cards.append({"id": int(p["productId"]), "n": p["name"], "d": dex(p["name"]), "no": ext.get("Number", ""),
                                  "r": rarity, "img": p.get("imageUrl") or "", "url": p.get("url") or ""})
            if cards:
                rows = {}
                for r in get(f"{BASE}/{g['groupId']}/prices")["results"]:
                    rows.setdefault(r["productId"], []).append(r)
                for c in cards:
                    c["p"], c["ask"] = price(rows.get(c["id"], []), rate)
                sets.append({"id": int(g["groupId"]), "name": g["name"], "code": g.get("abbreviation") or "",
                             "date": (g.get("publishedOn") or "")[:10], "pack": pack_art(products), "cards": cards})
        except Exception as e:
            failed.append(g["name"])
            print(f"\n{g['name']}: {e!r}")
        time.sleep(0.15)
    print()
    if not sets:
        sys.exit(f"No Art Rare cards found. Rarity names seen: {sorted(seen)}")

    cards = [c for s in sets for c in s["cards"]]
    check(cards, sets, rate)
    sets.sort(key=lambda s: s["date"], reverse=True)
    data = {"built": datetime.date.today().isoformat(), "rate": rate, "dex": DEX, "sets": sets}
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", blob)
    out = HERE / "pokemon-tracker.html"
    out.write_text(html, encoding="utf-8")

    print(f"Done: {out}")
    print(f"{len(sets)} sets, {sum(c['r'] == 'AR' for c in cards)} AR, {sum(c['r'] == 'SAR' for c in cards)} SAR, "
          f"{sum(c['p'] is None for c in cards)} with no price, rate {rate}")
    print("Sets with no booster art:", ", ".join(s["name"] for s in sets if not s["pack"]) or "none")
    if failed:
        print("WARNING, sets that failed to load (run again):", ", ".join(failed))
    if os.environ.get("GITHUB_ACTIONS"):
        report(sets, cards, seen, failed, rate)
        if failed:
            sys.exit(1)  # keep the previous page online


if __name__ == "__main__":
    main()
