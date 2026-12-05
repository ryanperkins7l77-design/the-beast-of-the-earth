import os,tempfile,unittest
from universal_intelligence import run,ENVIRONMENTS
class IntegrationTests(unittest.TestCase):
    def test_environments(self):
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"shared.sqlite")
            for env in ENVIRONMENTS:
                for slot in range(1,8):
                    result=run(p,env,slot,[{"id":"sample","prompt":"Test"}],routes={"fixture":lambda t:{"ok":True,"result":{"text":"fixture"}}})
                    self.assertEqual(result["status"],"completed")
                    self.assertEqual(result["slot"],slot)
    def test_no_route(self):
        self.assertEqual(run("unused","dot",7,[],routes={})["status"],"blocked")
    def test_invalid_slot(self):
        with self.assertRaises(ValueError):
            run("unused","chatgpt",8,[],routes={})
if __name__=="__main__":
    unittest.main()
