"""Bad source data must stop the build, so the last good page stays online."""
import os, pathlib, tempfile, unittest, urllib.error
import build

real_get = build.get

os.environ.pop("GITHUB_ACTIONS", None)  # no fake notices on the run page


def fake(rate=1.5, sets=build.MIN_SETS, prices=True, bad_id=False):
    def get(url):
        if url == build.FX:
            return {"rates": {"AUD": rate}}
        if url.endswith("/groups"):
            return {"results": [{"groupId": g, "name": f"Set {g}"} for g in range(1, sets + 1)]}
        g = int(url.split("/")[-2])
        ids = [g * 1000 + n for n in range(25)]
        if url.endswith("/prices"):
            return {"results": [{"productId": i, "marketPrice": 2.0} for i in ids] if prices else []}
        cards = [{"productId": i, "name": f"Card {i}", "extendedData": [{"name": "Rarity", "value": "Art Rare"}]} for i in ids]
        cards.append({**cards[0], "productId": 7, "name": "Big (Jumbo)"})
        cards.append({"productId": 567749, "name": "Iono", "extendedData": [{"name": "Rarity", "value": "None"}]})
        if bad_id:
            cards[0]["productId"] = '"><img src=x onerror=alert(1)>'
        return {"results": cards}
    return get


class Build(unittest.TestCase):
    def run_build(self, **kw):
        build.get, build.time.sleep = fake(**kw), lambda s: None
        with tempfile.TemporaryDirectory() as d:
            here = pathlib.Path(d)
            (here / "template.html").write_text("/*DATA*/null", encoding="utf-8")
            build.HERE = here
            build.main()
            return (here / "pokemon-tracker.html").read_text(encoding="utf-8")

    def test_good_data(self):
        page = self.run_build()
        self.assertIn('"p":3.0', page)
        self.assertNotIn("Jumbo", page)
        self.assertIn('"n":"Iono","d":0,"no":"","r":"SAR"', page)

    def test_removed_set_does_not_stop_the_build(self):
        def gone(request, timeout):
            raise urllib.error.HTTPError(request.full_url, code, "", {}, None)
        old, build.urllib.request.urlopen, build.time.sleep = build.urllib.request.urlopen, gone, lambda s: None
        try:
            code = 404
            self.assertEqual(real_get("https://x/1/products"), {"results": []})
            for code, url in ((500, "https://x/1/products"), (404, "https://x/1/prices"), (404, "https://x/groups")):
                with self.assertRaises(RuntimeError):
                    real_get(url)
        finally:
            build.urllib.request.urlopen = old

    def test_dex_numbers(self):
        for name, number in (("Hop's Wooloo - 112/100", 831), ("Porygon-Z - 077/066", 474), ("Mewtwo ex - 1/1", 150),
                             ("Mr. Mime - 1/1", 122), ("Farfetch'd", 83), ("Flabébé", 669), ("Iono - 350/190", 0)):
            self.assertEqual(build.dex(name), number, name)

    def test_bad_data_stops(self):
        for kw in ({"rate": 0}, {"sets": build.MIN_SETS - 1}, {"prices": False}, {"bad_id": True}):
            with self.subTest(kw), self.assertRaises(SystemExit):
                self.run_build(**kw)


if __name__ == "__main__":
    unittest.main()
