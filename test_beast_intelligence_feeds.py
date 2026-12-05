import os,tempfile,unittest
from datetime import datetime,timezone
from beast_intelligence_feeds import collect,FEEDS
class FeedTests(unittest.TestCase):
    def test_cache_and_validation(self):
        fixtures={"worldbank":[{},[{"id":"US"}]],"wikidata":{"entities":{"Q42":{}}},"noaa-space-weather":[["time","kp"],["example",1]],"nasa-exoplanets":[{"pl_name":"Example"}],"openalex":{"results":[{"id":"example"}]},"space-biology":{"study":{}},"asteroid-orbits":{"object":{"name":"Eros"},"orbit":{"id":"1"},"signature":{"version":"1"}},"heliophysics-catalog":{"catalog":[{"id":"example"}]},"solar-imagery":{"SDO":{}},"lunar-catalog":{"collection":{"items":[{}]}},"mars-catalog":{"collection":{"items":[{}]}},"deep-space-catalog":{"collection":{"items":[{}]}},"jwst-mast":{"data":[{"obs_id":"example","obs_collection":"JWST","dataRights":"PUBLIC"}]},"civil-orbit-stations":[{"NORAD_CAT_ID":25544,"EPOCH":"2026-12-05T00:00:00","MEAN_MOTION":15.5,"INCLINATION":51.6,"ECCENTRICITY":0.001,"RA_OF_ASC_NODE":0,"ARG_OF_PERICENTER":0,"MEAN_ANOMALY":0,"BSTAR":0,"MEAN_MOTION_DOT":0,"MEAN_MOTION_DDOT":0}],"earth-observation-nasa":{"feed":{"entry":[{"id":"example"}]}},"earth-observation-copernicus":{"value":[{"Id":"example","Name":"example"}]}}
        stamp=datetime.now(timezone.utc).isoformat()
        fixtures.update({"live-solar-wind":[{"time_tag":stamp,"proton_speed":400}],"live-goes-xray":[{"time_tag":stamp,"flux":0.000001}]})
        lookup={v[0]:fixtures[k] for k,v in FEEDS.items()}
        with tempfile.TemporaryDirectory() as d:
            db=os.path.join(d,"cache.db")
            first=collect(db,fetch=lambda url:lookup[url])
            self.assertTrue(all(x["status"]=="retrieved" for x in first))
            second=collect(db,fetch=lambda url:None)
            self.assertTrue(all(x["status"]=="cached" for x in second))
            self.assertEqual([x["sha256"] for x in first],[x["sha256"] for x in second])
    def test_bad_response(self):
        with tempfile.TemporaryDirectory() as d:
            result=collect(os.path.join(d,"cache.db"),["worldbank"],fetch=lambda url:{})
            self.assertEqual(result[0]["status"],"blocked")
if __name__=="__main__":
    unittest.main()
