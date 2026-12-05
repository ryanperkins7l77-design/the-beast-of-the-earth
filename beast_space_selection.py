"""Trusted local source selection for public civilian scientific intelligence."""
import json, sqlite3, hashlib, time
from contextlib import closing
from beast_intelligence_feeds import FEEDS, collect

SOURCES = {
    "iss": ("Space stations", ("civil-orbit-stations", "space-biology")),
    "tiangong": ("Space stations", ("civil-orbit-stations",)),
    "jwst": ("Deep space", ("jwst-mast",)),
    "goes": ("Solar and weather", ("live-goes-xray",)),
    "solar-wind": ("Solar and weather", ("live-solar-wind",)),
    "noaa": ("Solar and weather", ("noaa-space-weather",)),
    "helioviewer": ("Solar and weather", ("solar-imagery",)),
    "heliophysics": ("Solar and weather", ("heliophysics-catalog",)),
    "nasa-earth": ("Earth observation", ("earth-observation-nasa",)),
    "sentinel": ("Earth observation", ("earth-observation-copernicus",)),
    "lunar": ("Planetary exploration", ("lunar-catalog",)),
    "mars": ("Planetary exploration", ("mars-catalog",)),
    "asteroids": ("Planetary exploration", ("asteroid-orbits",)),
    "exoplanets": ("Deep space", ("nasa-exoplanets",)),
    "deep-space": ("Deep space", ("deep-space-catalog",)),
}
def selection(ids=(),groups=()):
    if any(i not in SOURCES for i in ids) or any(g not in {v[0] for v in SOURCES.values()} for g in groups):
        raise ValueError("Unknown source or group")
    chosen=tuple(dict.fromkeys([*ids,*[i for i,v in SOURCES.items() if v[0] in groups]]))
    return chosen,tuple(dict.fromkeys(f for i in chosen for f in SOURCES[i][1]))
def refresh(db,ids=(),groups=(),fetch=None):
    chosen,feeds=selection(ids,groups)
    results=collect(db,feeds,**({} if fetch is None else {"fetch":fetch}))
    return {"selected":chosen,"feeds":results}
def save_selection(db,name,ids=(),groups=()):
    chosen,_=selection(ids,groups)
    if not isinstance(name,str) or not name.strip() or len(name)>80:
        raise ValueError("Invalid selection name")
    with closing(sqlite3.connect(db)) as con,con:
        con.execute("CREATE TABLE IF NOT EXISTS space_selections(name TEXT PRIMARY KEY, ids TEXT)")
        con.execute("INSERT OR REPLACE INTO space_selections VALUES(?,?)",(name,json.dumps(chosen)))
def load_selection(db,name):
    with closing(sqlite3.connect(db)) as con:
        row=con.execute("SELECT ids FROM space_selections WHERE name=?",(name,)).fetchone()
    if row is None: raise KeyError(name)
    return selection(json.loads(row[0]))[0]
def station_record(db,station):
    """Retrieve selected public station catalog record, not calculated GPS position."""
    norad={"iss":"25544","tiangong":"48274"}[station]
    with closing(sqlite3.connect(db)) as con:
        row=con.execute("SELECT url,retrieved,digest,body FROM intelligence_cache WHERE feed=?",("civil-orbit-stations",)).fetchone()
    if not row:return {"status":"unavailable"}
    url,ts,digest,body=row
    if hashlib.sha256(body.encode()).hexdigest()!=digest:return {"status":"integrity_failure"}
    match=next((r for r in json.loads(body) if str(r.get("NORAD_CAT_ID"))==norad),None)
    return {"status":"available" if match else "unavailable","source":url,"retrieved":ts,"cache_stale":time.time()-ts>FEEDS["civil-orbit-stations"][1],"record":match,"position_calculated":False}
