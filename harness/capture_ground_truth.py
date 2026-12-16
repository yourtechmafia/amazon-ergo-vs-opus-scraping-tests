"""Capture ground truth for T1-T4 from the practice sites with plain HTTP (no ScrapingBee credits)."""
import json, re, time, requests
from bs4 import BeautifulSoup
B = "https://books.toscrape.com/"
H = {"User-Agent": "ergo-vs-opus-scraping-tests ground-truth capture (github.com/yourtechmafia)"}
def get(url):
    r = requests.get(url, headers=H, timeout=30); r.raise_for_status(); time.sleep(1)
    return BeautifulSoup(r.content, "lxml")  # bytes: the site sends no charset
def listing(n):
    s = get(f"{B}catalogue/page-{n}.html")
    return [{"title": a.h3.a["title"], "price": a.select_one(".price_color").text.strip(),
             "url": B + "catalogue/" + a.h3.a["href"]} for a in s.select("article.product_pod")]
p1 = listing(1)
t1 = [{"title": b["title"], "price": b["price"]} for b in p1]
pages = [p1] + [listing(n) for n in range(2, 6)]
t2 = [b["title"] for pg in pages for b in pg]
RATING = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
t4_urls = [p1[i]["url"] for i in (0, 4, 9, 14, 19)]
t4 = []
for u in t4_urls:
    s = get(u)
    table = {r.th.text.strip(): r.td.text.strip() for r in s.select("table.table tr")}
    t4.append({"url": u, "title": s.select_one(".product_main h1").text.strip(),
               "price": s.select_one(".product_main .price_color").text.strip(),
               "availability": table["Availability"], "upc": table["UPC"],
               "rating": RATING[[c for c in s.select_one(".product_main .star-rating")["class"] if c != "star-rating"][0]]})
q = get("https://quotes.toscrape.com/")
t3 = [{"text": d.select_one(".text").text.strip(), "author": d.select_one(".author").text.strip()} for d in q.select(".quote")]
js = requests.get("https://quotes.toscrape.com/js/", headers=H, timeout=30).text
t3_plain_has_quotes = bool(BeautifulSoup(js, "lxml").select(".quote"))
for name, data in [("T1", t1), ("T2", t2), ("T3", t3), ("T4", t4)]:
    json.dump(data, open(f"ground_truth/{name}.json", "w"), indent=1, ensure_ascii=False)
print("T1", len(t1), t1[0]); print("T2", len(t2), len(set(t2)), "unique"); print("T3", len(t3), t3[0]["author"], "| plain /js/ fetch has .quote elements:", t3_plain_has_quotes, "| quotes in raw JS data:", js.count('"author"'))
print("T4", len(t4), t4[0])
