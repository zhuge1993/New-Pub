import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from manager import prepare,verify,receive_report,get_manifest,safe_name,encode
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name)
        self.out=self.root/"runs";self.out.mkdir()
        self.exe=self.root/"test.exe";self.exe.write_bytes(b"synthetic, not executable")
        self.plugin=self.root/"test.dll";self.plugin.write_bytes(b"synthetic, not a plugin")
        self.file=self.root/"input.txt";self.file.write_text("fixture")
    def tearDown(self):self.t.cleanup()
    def new(self):return prepare(self.out,self.exe,[self.plugin],[self.file])
    def report(self,run):
        v=verify(run)
        return {"schema":1,"run_id":v["run_id"],"manifest_sha256":v["manifest_sha256"],
                "exe_exit_code":0,"plugin_loaded":True,"reset_verified":True}
    def test_integrity(self):
        r=self.new();v=verify(r);self.assertEqual(v["artifact_count"],3)
        self.assertFalse(v["guest_started"]);self.assertEqual(v["acceptance"],"not_tested")
    def test_unique(self):
        a=self.new();b=self.new();self.assertNotEqual(a,b)
    def test_no_change_source(self):
        r=self.new();(r/"exe"/self.exe.name).write_bytes(b"changed")
        self.assertEqual(self.exe.read_bytes(),b"synthetic, not executable")
        with self.assertRaises(ValueError):verify(r)
    def test_missing(self):
        r=self.new();(r/"plugin"/self.plugin.name).unlink()
        with self.assertRaises(ValueError):verify(r)
    def test_extra(self):
        r=self.new();(r/"file"/"extra.txt").write_text("no")
        with self.assertRaises(ValueError):verify(r)
    def test_symlink_source(self):
        p=self.root/"link.exe";p.symlink_to(self.exe)
        with self.assertRaises(ValueError):prepare(self.out,p)
    def test_symlink_staged(self):
        r=self.new();p=r/"exe"/self.exe.name;p.unlink();p.symlink_to(self.exe)
        with self.assertRaises(ValueError):verify(r)
    def test_case_collision(self):
        other=self.root/"TEST.DLL";other.write_bytes(b"other")
        with self.assertRaises(ValueError):prepare(self.out,self.exe,[self.plugin,other])
    def test_limits(self):
        with patch("manager.MAX_FILE",2),self.assertRaises(ValueError):self.new()
        with patch("manager.MAX_COUNT",1),self.assertRaises(ValueError):self.new()
    def test_names(self):
        for n in ("CON.exe","a.","../hello","a:b","a?b"):
            with self.assertRaises(ValueError):safe_name(n)
    def test_wrong_report(self):
        run=self.new();r=self.report(run);r["run_id"]="different"
        with self.assertRaises(ValueError):receive_report(run,encode(r))
    def test_report_unverified(self):
        run=self.new();r=self.report(run);v=receive_report(run,encode(r))
        self.assertFalse(v["guest_execution_verified"])
        self.assertEqual(v["acceptance"],"review_required_unverified")
        with self.assertRaises(FileExistsError):receive_report(run,encode(r))
    def test_invalid_report(self):
        run=self.new();r=self.report(run);r["plugin_loaded"]="true"
        with self.assertRaises(ValueError):receive_report(run,encode(r))
    def test_manifest_path(self):
        run=self.new();p=run/"manifest.json";m=json.loads(p.read_text());m["artifacts"][0]["path"]="exe/../escape"
        p.write_bytes(encode(m))
        with self.assertRaises(ValueError):get_manifest(run)
    def test_oversized_report(self):
        run=self.new()
        with self.assertRaises(ValueError):receive_report(run,b"x"*8193)
    def test_failed_report_is_not_passed(self):
        run=self.new();r=self.report(run);r["exe_exit_code"]=1;r["plugin_loaded"]=False
        v=receive_report(run,encode(r));self.assertEqual(v["acceptance"],"review_required_unverified")
if __name__=="__main__":unittest.main()
