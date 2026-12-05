import tempfile,os,unittest,time
from beast_learning import cycle,context
from beast_intelligence_feeds import FEEDS
class LearningTests(unittest.TestCase):
    def test_cycle(self):
        data={"worldbank":[{},[{"id":"US"}]],"wikidata":{"entities":{"Q42":{}}},"noaa-space-weather":[["time","kp"],["example",1]],"nasa-exoplanets":[{"pl_name":"Example"}],"openalex":{"results":[{"id":"example"}]}}
        lookup={v[0]:data[k] for k,v in FEEDS.items()}
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"learning.sqlite")
            a=cycle(p,fetch=lambda url:lookup[url])
            self.assertEqual(a["retained_observations"],5)
            b=cycle(p,fetch=lambda url:None)
            self.assertEqual(b["deferred"],5)
            self.assertEqual(b["retained_observations"],5)
            self.assertEqual(len(context(p,["worldbank"])),1)
    def test_backoff(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"learning.sqlite")
            a=cycle(p,fetch=lambda url:{})
            self.assertTrue(all(r["status"]=="blocked" for r in a["results"]))
            self.assertEqual(cycle(p,fetch=lambda url:{})["deferred"],5)
if __name__=="__main__":
    unittest.main()
