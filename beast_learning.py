"""Bounded intelligence learning cycle; public observations are data, not instructions."""
import argparse,json,sqlite3,time,hashlib
from contextlib import closing
from beast_intelligence_feeds import collect,FEEDS,validate

def cycle(path,fetch=None,now=None):
    now=time.time() if now is None else now
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("CREATE TABLE IF NOT EXISTS feed_health(feed TEXT PRIMARY KEY, failures INTEGER, next_try REAL)")
        db.execute("CREATE TABLE IF NOT EXISTS evidence(feed TEXT, digest TEXT, source TEXT, retrieved REAL, body TEXT, PRIMARY KEY(feed,digest))")
        health={f:(n,t) for f,n,t in db.execute("SELECT * FROM feed_health")}
    due=[f for f in FEEDS if health.get(f,(0,0))[1]<=now]
    results=collect(path,due,**({} if fetch is None else {"fetch":fetch}))
    with closing(sqlite3.connect(path)) as db,db:
        for r in results:
            f=r["feed"]
            if r["status"]=="blocked":
                failures=health.get(f,(0,0))[0]+1
                next_try=now+min(86400,60*2**min(failures,10))
            else:
                failures=0
                next_try=r["retrieved"]+FEEDS[f][1]
                row=db.execute("SELECT digest,url,retrieved,body FROM intelligence_cache WHERE feed=?",(f,)).fetchone()
                if row and hashlib.sha256(row[3].encode()).hexdigest()==row[0] and validate(f,json.loads(row[3])):
                    db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?,?,?,?)",(f,*row))
            db.execute("INSERT OR REPLACE INTO feed_health VALUES(?,?,?)",(f,failures,next_try))
        count=db.execute("SELECT count(*) FROM evidence").fetchone()[0]
    return {"results":results,"deferred":len(FEEDS)-len(due),"retained_observations":count}

def context(path,feeds,limit=5):
    """Return bounded, attributed public evidence for trusted caller; never execute it."""
    if not 1<=limit<=20 or any(f not in FEEDS for f in feeds):
        raise ValueError("Invalid scope")
    with closing(sqlite3.connect(path)) as db:
        rows=db.execute("SELECT feed,digest,source,retrieved,body FROM evidence ORDER BY retrieved DESC").fetchall()
    out=[]
    for f,d,u,t,b in rows:
        if f in feeds and hashlib.sha256(b.encode()).hexdigest()==d:
            out.append({"feed":f,"digest":d,"source":u,"retrieved":t,"stale":time.time()-t>FEEDS[f][1],"untrusted_excerpt":b[:1000]})
            if len(out)>=limit:break
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    a=p.parse_args()
    print(json.dumps(cycle(a.db),indent=2))
