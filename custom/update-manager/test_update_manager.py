import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import update_manager as u

FIXTURES=Path(__file__).parent/"fixtures"
class Tests(unittest.TestCase):
    def setup_plan(self):
        return [u.fixture(FIXTURES,n) for n in ("release.json","commit.json","compare.json")]
    def test_select(self):
        p=u.plan(*self.setup_plan(),["plugin-contract"])
        self.assertEqual(p["unique_paths"],5)
        self.assertTrue(p["update_available"])
        self.assertIn("v0.2.33",p["update_message"])
        self.assertEqual(len(p["selected_paths"]),1)
        self.assertEqual(p["review_status"],"no_changes_applied")
    def test_rename(self):
        p=u.plan(*self.setup_plan(),["docs"])
        self.assertEqual(len(p["selected_paths"]),2)
    def test_cap(self):
        x=self.setup_plan(); x[2]["files"]=[{"filename":f"backend/{i}.go"} for i in range(300)]
        self.assertFalse(u.plan(*x,[])["inventory_complete"])
    def test_baseline(self):
        p=u.plan({"tag_name":u.load_lock()["tag"]},{"sha":u.load_lock()["commit"]},{},[])
        self.assertEqual(p["unique_paths"],0)
        self.assertFalse(p["update_available"])
    def test_divergence(self):
        x=self.setup_plan();x[2]["status"]="diverged"
        with self.assertRaises(ValueError):u.plan(*x,[])
    def test_prerelease(self):
        x=self.setup_plan(); x[0]["prerelease"]=True
        with self.assertRaises(ValueError):u.plan(*x,[])
    def test_local_git_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            def git(*a):
                return subprocess.check_output(["git","-C",td,*a],stderr=subprocess.DEVNULL).decode().strip()
            git("init","-q");git("config","user.email","test@example.invalid");git("config","user.name","Test")
            git("remote","add","origin","https://github.com/Wei-Shaw/sub2api.git")
            f=Path(td)/"README.md";f.write_text("first")
            git("add",".");git("commit","-qm","base");base=git("rev-parse","HEAD")
            f.write_text("second");git("add",".");git("commit","-qm","second");target=git("rev-parse","HEAD")
            self.assertEqual(u.local_files(td,base,target),[{"status":"modified","filename":"README.md"}])
            git("remote","set-url","origin","https://example.invalid/repo")
            with self.assertRaises(ValueError):u.local_files(td,base,target)
    def test_changed_baseline(self):
        base={"repo":u.REPO,"tag":"v0.2.33","commit":"a"*40}
        release={"tag_name":"v0.2.34"}
        commit={"sha":"b"*40}
        compare={"status":"ahead","base_commit":{"sha":"a"*40},"merge_base_commit":{"sha":"a"*40},"files":[]}
        p=u.plan(release,commit,compare,[],baseline=base)
        self.assertEqual(p["baseline"]["tag"],"v0.2.33")
        self.assertEqual(p["target"]["commit"],"b"*40)
    def test_invalid_lock(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"lock.json"
            for invalid in ({"repo":"https://example.invalid/repo","tag":"v0.2.32","commit":"a"*40},
                            {"repo":u.REPO,"tag":"refs/heads/main","commit":"a"*40},
                            {"repo":u.REPO,"tag":"v0.2.32","commit":"bad"}):
                f.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):u.load_lock(f)
    def test_verified_local_head(self):
        with tempfile.TemporaryDirectory() as td:
            def git(*a):
                return subprocess.check_output(["git","-C",td,*a],stderr=subprocess.DEVNULL).decode().strip()
            git("init","-q");git("config","user.email","test@example.invalid");git("config","user.name","Test")
            git("remote","add","origin","https://github.com/Wei-Shaw/sub2api.git")
            f=Path(td)/"README.md";f.write_text("first");git("add",".");git("commit","-qm","base");base=git("rev-parse","HEAD")
            f.write_text("second");git("add",".");git("commit","-qm","second");target=git("rev-parse","HEAD")
            with self.assertRaises(ValueError):u.local_files(td,base,target,verify_head=True)
            git("checkout","-q","--detach",base)
            self.assertEqual(len(u.local_files(td,base,target,verify_head=True)),1)
    def test_online_baseline_tag_mismatch(self):
        from unittest.mock import patch
        with patch.object(u,"api_json",return_value={"sha":"b"*40}) as mocked:
            self.assertEqual(u.main([]),1)
            mocked.assert_called_once_with("/commits/v0.2.32")
    def test_cli(self):
        out=subprocess.check_output(["python3",str(Path(__file__).parent/"update_manager.py"),"--fixture-dir",str(FIXTURES),"--select","plugin-contract"])
        self.assertEqual(json.loads(out)["selected_paths"][0]["path"],"backend/pkg/pluginapi/v1/plugin.proto")

if __name__=="__main__":unittest.main()
