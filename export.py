import re
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__)); os.environ["AGENDA_ROOT"] = ROOT; os.chdir(ROOT)
import state_senate, senate_data, issue_meta, gov_data, gov2

d = json.load(open("data.json"))
d["ss"] = state_senate.data()
d["issues"] = [list(x) for x in senate_data.ISSUES]
d["meta"] = {k: {"s": issue_meta.SHORT[k], "full": issue_meta.FULL[k], "area": a_, "need": n_, "who": w_}
             for k, s_, a_, n_, w_ in issue_meta.META}
d["areas"] = [list(x) for x in issue_meta.AREAS]
d["why"] = issue_meta.WHY
d["power"] = sorted(issue_meta.POWER)
d["spower"] = sorted(gov2.STATE_POWER)
d["gareas"] = [list(x) for x in gov2.GAREAS]
d["gi"] = [list(x) for x in gov2.GI]
d["gold"] = sorted(gov2.OLD)
party = {r[1]: r[3] for r in senate_data.ROSTER}
# office status (e.g. "Senator-elect", race calls) follows the roster files
_sst = {r[1]: r[4] for r in senate_data.ROSTER}
for x in d["sen"]: x["s"] = _sst.get(x["id"], x["s"])
_gst = {r[0]: r[3] for r in gov_data.GOVS}
for g in d["gov"]: g["s"] = _gst.get(g["st"], g["s"])
for x in d["sen"]:
    x["r"] = {k: list(v) for k, v in senate_data.senator_record(x["id"], party[x["id"]]).items()}
import hegseth as _heg
_HEG_ON = any(k == "heg" for k, *_ in issue_meta.META)
for x in d["sen"]:
    if _HEG_ON and x["id"] in _heg.POS:
        _p = _heg.POS[x["id"]]; x["r"]["heg"] = [_p[0], _p[1]]
NFS = "No specific statement found."
for g in d["gov"]:
    sp = {k: list(v) for k, v in gov2.gov_new(g["st"], g["p"]).items()}
    for k in gov2.OLD:
        t = g["pos"].get(k, NFS)
        if g["st"] in gov2.POS and k in gov2.POS[g["st"]]:
            sp[k] = list(gov2.POS[g["st"]][k])
        elif t == NFS:
            sp[k] = ["Unclear", "No statement or action found."]
        else:
            sp[k] = ["Noted", t]
    g["sp"] = sp
    g["status"].update(gov2.status2(g["st"]))
for S in d["ss"]:
    S["govsp"] = next(g["sp"] for g in d["gov"] if g["st"] == S["st"])
    S.pop("govpos", None)
import sys; sys.path.insert(0, ROOT + "/champ"); sys.path.insert(0, ROOT + "/fc")
from apply_fc import apply as _fc
_fcurls = _fc(d)
_sid = {s["n"]: s["id"] for s in d["sen"]}; _gst = {g["n"]: g["st"] for g in d["gov"]}
# Finished votes: post-vote confirmed ballots ("voted": vh | other | schumer in fc/manual.json; the latest entry
# carrying the field wins) and the "by elimination" fill-in once every non-Schumer ballot is named.
d["decided"] = issue_meta.DECIDED
# States tab "Jan. 1 laws" view: top new state laws taking effect Jan 1 (jan1/laws.json; the daily run keeps it current until that date).
d["jan1"] = json.load(open("jan1/laws.json"))
d["voted"], d["elim"] = {}, {}
for _m in json.load(open("fc/manual.json")):
    if "voted" in _m and _m["who"] in _sid:
        d["voted"].setdefault(_sid[_m["who"]], {})[_m["key"]] = _m["voted"]
for _k, _F in issue_meta.DECIDED.items():
    _el = [x for x in d["sen"] if x["p"] == "D" and x["r"].get(_k, ["N/A"])[0] != "N/A"]
    _cf = [d["voted"].get(x["id"], {}).get(_k) for x in _el]
    if _cf.count("vh") == _F["n"] and _cf.count("other") == _F["board"]["o"]:
        d["elim"][_k] = []
        for x, _c in zip(_el, _cf):
            if _c: continue
            _st, _ev = x["r"][_k][0], x["r"][_k][1]
            if _st in ("Support", "Lean support"): continue   # said so themselves
            x["r"][_k] = ["Support", f"By elimination: didn't say how they voted, but all {_F['n'] + _F['board']['o']} non-Schumer ballots ({_F['n']} Van Hollen, {_F['board']['o']} other) are tied to other senators' own post-vote statements, so this ballot was Schumer's ({_F['d']}). Earlier: {_ev}"]
            d["elim"][_k].append(x["id"])
d["curl"] = {"sen": {f"{_sid[n]}|{k}": u for (sd,n,k),u in _fcurls.items() if sd=="sen" and n in _sid}, "gov": {f"{_gst[n]}|{k}": u for (sd,n,k),u in _fcurls.items() if sd=="gov" and n in _gst}}
if _HEG_ON: d["curl"]["sen"].update({f"{i}|heg": p[2] for i, p in _heg.POS.items()})
# old governor keys folded into wider ones (gov2.FOLD): the stronger stance wins, with its source
_RANK = {"Support": 5, "Lean support": 4, "Mixed": 3, "Lean oppose": 2, "Oppose": 1}
for g in d["gov"]:
    for _old, _new in gov2.FOLD.items():
        _o = g["sp"].pop(_old, None)
        _ou = d["curl"]["gov"].pop(f"{g['st']}|{_old}", None)
        if _o and _RANK.get(_o[0], 0) > _RANK.get(g["sp"].get(_new, ["Unclear"])[0], 0):
            g["sp"][_new] = _o
            if _ou: d["curl"]["gov"][f"{g['st']}|{_new}"] = _ou
            else: d["curl"]["gov"].pop(f"{g['st']}|{_new}", None)
            _fcurls[("gov", g["n"], _new)] = _ou
            if not _ou: _fcurls.pop(("gov", g["n"], _new), None)
        _fcurls.pop(("gov", g["n"], _old), None)
d["hot"] = {"sen": sorted(issue_meta.HOT), "gov": sorted(gov2.HOT)}
d["curl"]["gov"].update({f"{st}|guard": u for st, u in gov2.GUARD_URLS.items()})
d["curl"]["ss"] = dict(state_senate.SS_URLS)
d.setdefault("hedge", {"sen": {}, "gov": {}})["ss"] = dict(state_senate.SS_HEDGE)
# measures removed from the site: drop any leftover research records for them (fc/out still holds old findings)
DROPPED = set(issue_meta.DROPPED)
for _x in d["sen"]:
    for _k in DROPPED: _x["r"].pop(_k, None)
d["curl"]["sen"] = {k: v for k, v in d["curl"]["sen"].items() if k.split("|")[-1] not in DROPPED}
d["hedge"]["sen"] = {k: v for k, v in d["hedge"]["sen"].items() if k.split("|")[-1] not in DROPPED}
_fcurls = {kk: v for kk, v in _fcurls.items() if not (kk[0] == "sen" and kk[2] in DROPPED)}
from build_champ import build as _bc
d["champ"], _st = _bc(d, _fcurls); print("champions", _st)
import os
d["mlinks"] = json.load(open(ROOT + "/fc/out/links.json")) if os.path.exists(ROOT + "/fc/out/links.json") else {"sen":{},"gov":{}}
import desc as _desc
sys.path.insert(0, ROOT + "/fc/polls")
from build_polls import build as _bp
_m = json.load(open(ROOT + "/fc/in/measures.json"))
_vk = ["sen:"+x["key"] for x in _m["senate"]] + ["gov:"+x["key"] for x in _m["governor"]]
d["polls"] = _bp(_vk, os.environ.get("POLLSRC", ROOT + "/fc/polls/out"))
for _k in DROPPED: d["polls"].pop("sen:"+_k, None) if isinstance(d["polls"], dict) else None; d["mlinks"].get("sen", {}).pop(_k, None)
_g = json.load(open(ROOT + "/gop/gop_tracker.json")); _gx = json.load(open(ROOT + "/gop/extras.json"))
d["gop"] = {"as_of": _g["as_of"], "window": _g["window"], "people": _g["people"], "photos": json.load(open(ROOT + "/gop/photos.json")), **_gx}
d["desc"] = {"sen": _desc.SEN, "gov": _desc.GOV}
import gsd as _gsd, spons as _sp
d["gsd"] = _gsd.build()
d["gsd"]["spons"] = {x["id"]: [k for k, v in x["r"].items() if k != "sch" and _sp.sponsored(v[0], v[1])] for x in d["sen"]}
import hopefuls as _hp
d["hope"] = _hp.HOPE
import natpush as _np
d["push"] = _np.PUSH
_NOREC = "No position on record yet."
for _x in d["sen"]:
    for _k, _v in _x["r"].items():
        if str(_v[1]).startswith("Not researched"): _v[1] = _NOREC
for _g in d["gov"]:
    for _k, _v in _g["sp"].items():
        if str(_v[1]).startswith("Not researched"): _v[1] = _NOREC
for _S in d["ss"]:
    for _k, _v in (_S.get("govsp") or {}).items():
        if str(_v[1]).startswith("Not researched"): _v[1] = _NOREC
import ladder as _lad
d["ladder"] = _lad.build(d)
_sen = [x for x in d["sen"] if "ppoint" not in x["id"]]
_sk = [i[0] for i in d["issues"] if i[0] not in ("sch", "heg")]
_ss = {k: (len(d["champ"]["sen"].get(k, [])), sum(x["r"][k][0] == "Support" for x in _sen)) for k in _sk}
_gk = [x[0] for x in d["gi"]]
_gs = {k: (len(d["champ"]["gov"].get(k, [])), sum(g["sp"].get(k, ["U"])[0] == "Support" for g in d["gov"])) for k in _gk}
# Top 10 priorities: ranked by how many 2026 Democratic winners campaigned on each item (see camp.py)
import camp as _camp
d["camp"] = _camp.build(d)
d["top10"], d["topcount"] = _camp.rank(d, d["camp"])
print("top10", d["top10"])
import oxford as _ox
d = _ox.walk(d)
# date each stance change; the site tags cells changed in the last 7 days "NEW STANCE"
import newstance as _ns
d["newst"] = _ns.update(d)
json.dump(d, open("data.json", "w"), ensure_ascii=False)
tpl = open("template.html").read()
blob = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
# the home card's measure count, written into the page itself so link previews (pages.py) match what the page shows
n_meas = sum(1 for x in d["issues"] if x[0] not in issue_meta.HOT)
tpl, n_hb = re.subn(r'(id="hb-sen">Review the )\d+( highest)', lambda m: f"{m.group(1)}{n_meas}{m.group(2)}", tpl)
assert n_hb == 1, "export.py: home card text for the Senate count not found"
open("index.html", "w").write(tpl.replace("__DATA__", blob))
print("ok", len(blob))
