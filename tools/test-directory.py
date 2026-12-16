"""Check current feed coverage, pagination, and related links."""
import json
import re
import runpy
from datetime import date
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
gen = runpy.run_path(str(root / "tools/generate-activity-pages.py"))
data = json.loads((Path(sys.argv[1]) if len(sys.argv)>1 else root / "activities/feed.json").read_text())
items = [dict(x, bankName=x["institution"], desc=x["summary"],
              seo=dict(search_title=x["searchTitle"], discount_phrase=x["discount"],
                       bank_short=gen["resolve_bank_profile"](x["institution"])[0]))
         for x in data["activities"]]
groups = gen["related_index"](items)
seen = set()
for x in items:
    targets = [y["id"] for y in gen["pick_related"](x, groups)]
    assert x["id"] not in targets and len(set(targets)) == len(targets) <= 6
    seen.update(targets)
    if any(len(groups[k][0]) > 1 for k in gen["related_keys"](x)):
        assert targets
ids = []
sizes = []
for n in range(1, (len(items)+99)//100 + 1):
    html = gen["directory"](items, date.fromisoformat(data["generatedAt"]), n)
    suffix = "" if n == 1 else f"page-{n}.html"
    assert f'rel="canonical" href="{gen["DIRECTORY"]}{suffix}"' in html
    assert ("archive.html" in html) == (n == 1)
    batch = re.findall(r'href="/activities/(\d+)\.html"', html)
    assert 0 < len(batch) <= 100
    ids.extend(batch)
    sizes.append(len(html.encode()))
assert ids == [x["id"] for x in items]
print("Pages, maximum bytes, total IDs, related targets:", len(sizes), max(sizes), len(ids), len(seen))
