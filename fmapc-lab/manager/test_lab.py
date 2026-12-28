import unittest
from xml.etree import ElementTree as ET
from lab import config, validated_root, linux_preflight
class LabTests(unittest.TestCase):
    def setUp(self):
        self.r=ET.fromstring(config("C:/FMAPC-test"))
    def test_mapped_only_two(self):
        m=self.r.findall("MappedFolders/MappedFolder")
        self.assertEqual(len(m),2)
        self.assertEqual([x.findtext("HostFolder") for x in m],
                         [r"C:\FMAPC-test\input",r"C:\FMAPC-test\plugins"])
    def test_read_only(self):
        self.assertTrue(all(x.text=="true" for x in self.r.findall("MappedFolders/MappedFolder/ReadOnly")))
    def test_no_network_or_redirection(self):
        for tag in ("Networking","ClipboardRedirection","AudioInput","VideoInput","PrinterRedirection","vGPU"):
            self.assertEqual(self.r.findtext(tag),"Disable")
    def test_protected(self):
        self.assertEqual(self.r.findtext("ProtectedClient"),"Enable")
    def test_no_auto_execution(self):
        self.assertIsNone(self.r.find("LogonCommand"))
    def test_memory(self):
        self.assertEqual(self.r.findtext("MemoryInMB"),"4096")
        for bad in (1,2047,8193,True):
            with self.assertRaises(ValueError):config("C:/test",bad)
    def test_invalid_roots(self):
        for p in ("C:/","relative","C:relative","//server/share/lab","C:/root/../test","C:/%USERPROFILE%/test"):
            with self.subTest(p=p),self.assertRaises(ValueError):validated_root(p)
    def test_xml_escaping(self):
        r=ET.fromstring(config("C:/test&lab"))
        self.assertEqual(r.findtext("MappedFolders/MappedFolder/HostFolder"),r"C:\test&lab\input")
    def test_preflight_no_launch(self):
        r=linux_preflight()
        if r["status"]!="not_linux":
            self.assertFalse(r["vm_started"])
            self.assertIn(r["status"],("blocked","host_checks_only"))
if __name__=="__main__":unittest.main()
