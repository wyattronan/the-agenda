"""Sanity checks run after every build. A run that fails these must not be published."""
import json, os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(ROOT, "data.json")))
html = open(os.path.join(ROOT, "index.html")).read()
problems = []
if len(html) < 1_000_000: problems.append(f"index.html is only {len(html):,} bytes")
if "__DATA__" in html: problems.append("data was not injected into the template")
if len(d["sen"]) != 100: problems.append(f"expected 100 Senate seats, found {len(d['sen'])}")
if len(d["gov"]) != 50: problems.append(f"expected 50 governors, found {len(d['gov'])}")
for s in d["sen"]:
    for k, v in s["r"].items():
        if not (isinstance(v, list) and len(v) >= 2 and v[0]):
            problems.append(f"bad Senate cell {s['n']}/{k}")
# A decided leader vote: the public record can't claim more votes than either side got.
import re
F = (d.get("decided") or {}).get("sch")
if F:
    fy, fn, fo = F["y"], F["n"], F["board"]["o"]
    vt = [v.get("sch") for v in d.get("voted", {}).values()]
    if vt.count("vh") > fn: problems.append(f"leader race: {vt.count('vh')} confirmed Van Hollen votes but he got {fn}")
    if vt.count("other") > fo: problems.append(f"leader race: {vt.count('other')} confirmed other ballots but there were {fo}")
    if "sch" in d.get("elim", {}) and any(s["p"] == "D" and s["r"]["sch"][0] in ("Oppose", "Lean oppose", "Other") and d.get("voted", {}).get(s["id"], {}).get("sch") is None for s in d["sen"]):
        problems.append("leader race: eliminated, but an unconfirmed Oppose/Other cell is left")
    st = [(s["r"].get("sch") or [""])[0] for s in d["sen"] if s.get("p") == "D"]
    voters = sum(1 for x in st if x != "N/A")
    pro = sum(1 for x in st if x in ("Support", "Lean support"))
    con = sum(1 for x in st if x in ("Oppose", "Lean oppose"))   # on record for Van Hollen
    oth = sum(1 for x in st if x == "Other")                       # voted for someone else
    if pro > fy: problems.append(f"leader race: {pro} on record for Schumer but he got {fy}")
    if con > fn: problems.append(f"leader race: {con} on record for Van Hollen but he got {fn}")
    if con + oth > voters - fy: problems.append(f"leader race: {con + oth} on record against Schumer but only {voters - fy} ballots weren't his")
    if "Lean oppose" in st: problems.append("leader race is final: Lean oppose cells should be Unclear")
L = d.get("ladder", {})
if not L or len(L.get("G", {})) != 50: problems.append("ladder scores missing")
if problems:
    print("CHECKS FAILED:\n- " + "\n- ".join(problems)); sys.exit(1)
print("checks passed")
