"""Capture today's T5 reference: top 10 organic URLs per query via ScrapingBee's Google API (light, 10 credits each)."""
import json, os, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import requests
from bench.tasks import T5_QUERIES

ref, credits = {}, 0
for q in T5_QUERIES:
    r = requests.get("https://app.scrapingbee.com/api/v1/google", params={"search": q},
                     headers={"Authorization": f"Bearer {os.environ['SCRAPINGBEE_API_KEY']}"}, timeout=150)
    r.raise_for_status()
    credits += int(r.headers.get("Spb-cost", 0))
    ref[q] = [row["url"] for row in r.json().get("organic_results", [])[:10]]
    print(q, len(ref[q]), ref[q][:3])
day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
Path("results").mkdir(exist_ok=True)
Path(f"results/t5_reference_{day}.json").write_text(json.dumps(ref, indent=1))
print("saved, credits:", credits)
