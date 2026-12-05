"""Bounded public intelligence retrieval. Fixed endpoints, no private data or credentials."""
import argparse
import hashlib
import json
import os
import sqlite3
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

FEEDS = {
    "worldbank": ("https://api.worldbank.org/v2/country/all?format=json&per_page=5",3600),
    "wikidata": ("https://www.wikidata.org/wiki/Special:EntityData/Q42.json",86400),
    "noaa-space-weather": ("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",900),
    "nasa-exoplanets": ("https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select%20top%201%20pl_name%20from%20ps%20where%20default_flag%3D1%20and%20pl_name%3D%27Kepler-22%20b%27&format=json",86400),
    "openalex": ("https://api.openalex.org/works?per_page=1",86400),
}
FEEDS.update({
    "space-biology": ("https://osdr.nasa.gov/osdr/data/osd/meta/48",86400),
    "asteroid-orbits": ("https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=433",86400),
    "heliophysics-catalog": ("https://cdaweb.gsfc.nasa.gov/hapi/catalog",86400),
    "solar-imagery": ("https://api.helioviewer.org/v2/getDataSources/",86400),
    "lunar-catalog": ("https://images-api.nasa.gov/search?q=lunar%20reconnaissance%20orbiter&media_type=image&page_size=3",86400),
    "mars-catalog": ("https://images-api.nasa.gov/search?q=mars%20reconnaissance%20orbiter&media_type=image&page_size=3",86400),
    "deep-space-catalog": ("https://images-api.nasa.gov/search?q=james%20webb&media_type=image&page_size=3",86400),
})
FEEDS["jwst-mast"] = ("https://mast.stsci.edu/api/v0/invoke?request=%7B%22service%22%3A%22Mast.Caom.Filtered%22%2C%22params%22%3A%7B%22columns%22%3A%22obs_id%2Cobs_collection%2CdataRights%2Ctarget_name%2Cinstrument_name%22%2C%22filters%22%3A%5B%7B%22paramName%22%3A%22obs_collection%22%2C%22values%22%3A%5B%22JWST%22%5D%7D%2C%7B%22paramName%22%3A%22dataRights%22%2C%22values%22%3A%5B%22PUBLIC%22%5D%7D%2C%7B%22paramName%22%3A%22proposal_id%22%2C%22values%22%3A%5B%221073%22%5D%7D%5D%7D%2C%22format%22%3A%22json%22%2C%22pagesize%22%3A3%2C%22page%22%3A1%7D",86400)
FEEDS.update({
    "civil-orbit-stations": ("https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=json",14400),
    "earth-observation-nasa": ("https://cmr.earthdata.nasa.gov/search/granules.json?short_name=MOD09GA&version=061&page_size=3&sort_key=-start_date",86400),
    "earth-observation-copernicus": ("https://catalogue.dataspace.copernicus.eu/odata/v1/Products?%24filter=Collection%2FName%20eq%20%27SENTINEL-2%27&%24top=3",86400),
})
FEEDS.update({
    "live-solar-wind": ("https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json",300),
    "live-goes-xray": ("https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json",300),
})
MAX_BYTES=2_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def request_json(url):
    req=urllib.request.Request(url,headers={"User-Agent":"BeastIntelligence/1.0 (https://github.com/ryanperkins7l77-design/the-beast-of-the-earth)","Accept":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Response exceeds limit")
    return json.loads(raw)

def validate(name,data):
    if name in ("live-solar-wind","live-goes-xray"):
        from datetime import datetime, timezone
        if not isinstance(data,list) or not data:
            return False
        field="proton_speed" if name=="live-solar-wind" else "flux"
        for row in reversed(data):
            if not isinstance(row,dict):
                continue
            value=row.get(field,row.get("speed") if name=="live-solar-wind" else None)
            stamp=row.get("time_tag")
            if type(value) not in (int,float) or value<0 or not isinstance(stamp,str):
                continue
            try:
                dt=datetime.fromisoformat(stamp.replace("Z","+00:00"))
                if dt.tzinfo is None:
                    dt=dt.replace(tzinfo=timezone.utc)
                age=time.time()-dt.timestamp()
                if -300<=age<=3600:
                    return True
            except ValueError:
                continue
        return False
    if name=="civil-orbit-stations":
        return isinstance(data,list) and bool(data) and any(str(x.get("NORAD_CAT_ID"))=="25544" and all(k in x for k in ("EPOCH","MEAN_MOTION","INCLINATION","ECCENTRICITY","RA_OF_ASC_NODE","ARG_OF_PERICENTER","MEAN_ANOMALY","BSTAR","MEAN_MOTION_DOT","MEAN_MOTION_DDOT")) for x in data if isinstance(x,dict))
    if name=="earth-observation-nasa":
        return isinstance(data,dict) and bool(data.get("feed",{}).get("entry"))
    if name=="earth-observation-copernicus":
        return isinstance(data,dict) and bool(data.get("value")) and all(x.get("Id") and x.get("Name") for x in data["value"])
    if name=="jwst-mast":
        return isinstance(data,dict) and isinstance(data.get("data"),list) and bool(data["data"]) and all(str(row.get("obs_collection","")).upper()=="JWST" and str(row.get("dataRights","")).upper()=="PUBLIC" and bool(row.get("obs_id")) for row in data["data"])
    if name=="space-biology":
        return isinstance(data,dict) and bool(data) and any(k in data for k in ("study","studies","OSD-48","metadata"))
    if name=="asteroid-orbits":
        return isinstance(data,dict) and bool(data.get("object")) and bool(data.get("orbit")) and bool(data.get("signature",{}).get("version"))
    if name=="heliophysics-catalog":
        return isinstance(data,dict) and isinstance(data.get("catalog"),list) and bool(data["catalog"])
    if name=="solar-imagery":
        return isinstance(data,dict) and any(k in data for k in ("SDO","SOHO","STEREO_A","PROBA2"))
    if name in ("lunar-catalog","mars-catalog","deep-space-catalog"):
        return isinstance(data,dict) and bool(data.get("collection",{}).get("items"))
    if name=="worldbank":
        return isinstance(data,list) and len(data)==2 and isinstance(data[1],list) and bool(data[1])
    if name=="wikidata":
        return isinstance(data,dict) and "Q42" in data.get("entities",{})
    if name=="noaa-space-weather":
        return isinstance(data,list) and bool(data) and (all(isinstance(row,dict) and isinstance(row.get("time_tag"),str) and type(row.get("Kp",row.get("kp_index"))) in (int,float) and 0<=row.get("Kp",row.get("kp_index"))<=9 for row in data) or (len(data)>1 and isinstance(data[0],list) and all(isinstance(row,list) and len(row)>=2 for row in data[1:])))
    if name=="nasa-exoplanets":
        return isinstance(data,list) and bool(data) and all(isinstance(x,dict) and "pl_name" in x for x in data)
    if name=="openalex":
        return isinstance(data,dict) and isinstance(data.get("results"),list) and bool(data["results"])
    return False

def collect(db_path,names=None,fetch=request_json):
    names=list(FEEDS) if names is None else list(dict.fromkeys(names))
    if any(n not in FEEDS for n in names):
        raise ValueError("Unregistered feed")
    with closing(sqlite3.connect(db_path)) as db,db:
        db.execute("CREATE TABLE IF NOT EXISTS intelligence_cache(feed TEXT PRIMARY KEY,url TEXT, retrieved REAL, digest TEXT, body TEXT)")
    def one(name):
        url,ttl=FEEDS[name]
        with closing(sqlite3.connect(db_path,timeout=30)) as db:
            old=db.execute("SELECT retrieved,digest FROM intelligence_cache WHERE feed=?",(name,)).fetchone()
        if old and time.time()-old[0]<ttl:
            return {"feed":name,"status":"cached","sha256":old[1],"retrieved":old[0],"source":url}
        try:
            data=fetch(url)
            if not validate(name,data):
                raise ValueError("Unexpected response schema")
            body=json.dumps(data,sort_keys=True,allow_nan=False)
            digest=hashlib.sha256(body.encode()).hexdigest()
            now=time.time()
            with closing(sqlite3.connect(db_path,timeout=30)) as db,db:
                db.execute("INSERT OR REPLACE INTO intelligence_cache VALUES(?,?,?,?,?)",(name,url,now,digest,body))
            return {"feed":name,"status":"retrieved","sha256":digest,"retrieved":now,"source":url}
        except urllib.error.HTTPError as exc:
            return {"feed":name,"status":"blocked","error":"HTTP "+str(exc.code),"source":url}
        except Exception as exc:
            return {"feed":name,"status":"blocked","error":type(exc).__name__,"source":url}
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(one,names))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    p.add_argument("--feed",action="append",choices=list(FEEDS))
    a=p.parse_args()
    print(json.dumps(collect(a.db,a.feed),indent=2))
