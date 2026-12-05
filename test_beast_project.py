import os,tempfile,unittest
from beast_project import run_project,Metrics
from beast_cooperate import SharedText
from beast_providers import ranked_routes

class ProjectTests(unittest.TestCase):
    def test_shared_context_and_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            db=os.path.join(d,"project.db")
            store=SharedText(db,["one.txt","two.txt"])
            store.write("one.txt",None,"original","owner")
            def editor(t):
                assert "original" in t["prompt"]
                return {"ok":True,"result":{"text":"updated"}}
            def forbidden(t):
                raise AssertionError("unauthorized route")
            out=run_project(db,{"one":["one.txt"],"two":["two.txt"]},[{"id":"1","path":"one.txt","prompt":"edit"}],{"one":editor,"two":forbidden})
            self.assertTrue(out[0]["ok"])
            self.assertEqual(store.read("one.txt")[1],"updated")
            self.assertEqual(Metrics(db).snapshot()[("one","editing")]["successes"],1)
    def test_rank(self):
        m={("slow","editing"):{"attempts":10,"successes":10,"mean_seconds":5},("fast","editing"):{"attempts":10,"successes":10,"mean_seconds":1}}
        self.assertEqual(ranked_routes({"category":"editing"},["slow","fast"],m)[0],"fast")
if __name__=="__main__":
    unittest.main()
