import tempfile,os,unittest,time
from datetime import datetime,timezone
from beast_learning import cycle,context
from beast_intelligence_feeds import FEEDS
class LearningTests(unittest.TestCase):
    def test_cycle(self):
        data={"worldbank":[{},[{"id":"US"}]],"wikidata":{"entities":{"Q42":{}}},"noaa-space-weather":[["time","kp"],["example",1]],"nasa-exoplanets":[{"pl_name":"Example"}],"openalex":{"results":[{"id":"example"}]},"space-biology":{"study":{}},"asteroid-orbits":{"object":{"name":"Eros"},"orbit":{"id":"1"},"signature":{"version":"1"}},"heliophysics-catalog":{"catalog":[{"id":"example"}]},"solar-imagery":{"SDO":{}},"lunar-catalog":{"collection":{"items":[{}]}},"mars-catalog":{"collection":{"items":[{}]}},"deep-space-catalog":{"collection":{"items":[{}]}},"jwst-mast":{"data":[{"obs_id":"example","obs_collection":"JWST","dataRights":"PUBLIC"}]},"civil-orbit-stations":[{"NORAD_CAT_ID":25544,"EPOCH":"2026-12-05T00:00:00","MEAN_MOTION":15.5,"INCLINATION":51.6,"ECCENTRICITY":0.001,"RA_OF_ASC_NODE":0,"ARG_OF_PERICENTER":0,"MEAN_ANOMALY":0,"BSTAR":0,"MEAN_MOTION_DOT":0,"MEAN_MOTION_DDOT":0}],"earth-observation-nasa":{"feed":{"entry":[{"id":"example"}]}},"earth-observation-copernicus":{"value":[{"Id":"example","Name":"example"}]}}
        stamp=datetime.now(timezone.utc).isoformat()
        data.update({"live-solar-wind":[{"time_tag":stamp,"proton_speed":400}],"live-goes-xray":[{"time_tag":stamp,"flux":0.000001}]})
        lookup={v[0]:data[k] for k,v in FEEDS.items()}
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"learning.sqlite")
            a=cycle(p,fetch=lambda url:lookup[url])
            self.assertEqual(a["retained_observations"],len(FEEDS))
            b=cycle(p,fetch=lambda url:None)
            self.assertEqual(b["deferred"],len(FEEDS))
            self.assertEqual(b["retained_observations"],len(FEEDS))
            self.assertEqual(len(context(p,["worldbank"])),1)
    def test_backoff(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"learning.sqlite")
            a=cycle(p,fetch=lambda url:{})
            self.assertTrue(all(r["status"]=="blocked" for r in a["results"]))
            self.assertEqual(cycle(p,fetch=lambda url:{})["deferred"],len(FEEDS))
if __name__=="__main__":
    unittest.main()
