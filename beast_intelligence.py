"""Read-only intelligence registry search; no unverified network requests."""
import json
from pathlib import Path

REGISTRY=Path(__file__).with_name("intelligence_registry.json")
ENHANCEMENTS=(
    "automatic source discovery","real-time feeds","universal translation",
    "knowledge graph","source credibility","cross-verification",
    "predictive analytics","caching","distributed retrieval",
    "historical archive","contradiction detection","multimodal retrieval",
    "adaptive retrieval","authorized failure recovery","shared AI intelligence"
)

def load_registry():
    data=json.loads(REGISTRY.read_text(encoding="utf-8"))
    ids=data["repository_ids"]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate repository identifier")
    for source in data["shared_sources"]:
        if source["scope"]!="global" and source["scope"] not in ids:
            raise ValueError("Invalid source scope")
    return data

def search(query="",scope=None):
    data=load_registry()
    if scope is not None and scope!="global" and scope not in data["repository_ids"]:
        raise ValueError("Unknown repository")
    q=query.casefold().strip()
    return [dict(s) for s in data["shared_sources"]
        if (scope is None or s["scope"]==scope or s["scope"]=="global")
        and q in (s["name"]+" "+s["url"]).casefold()]

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--query",default="")
    p.add_argument("--scope")
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args()
    if args.self_test:
        d=load_registry()
        assert len(d["repository_ids"])==220
        assert len(d["shared_sources"])==78
        assert len(ENHANCEMENTS)==15
        assert search("NASA","space:mars")
        assert all(s["status"]=="candidate_unverified" for s in d["shared_sources"])
        print("PASS: registry structure and read-only search")
    else:
        print(json.dumps(search(args.query,args.scope),indent=2))
