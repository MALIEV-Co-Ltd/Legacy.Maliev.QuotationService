import copy
import sys
from pathlib import Path
import tempfile
import unittest
import json
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).parents[1]))
import check_quotation_net11_wire as gate

class Net11WireBinding(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.testdll=self.root/gate.TEST_ASSEMBLY/"bin/Release/net11.0"/(gate.TEST_ASSEMBLY+".dll")
        self.trx=ET.Element(gate.NS+"TestRun")
        defs=ET.SubElement(self.trx,gate.NS+"TestDefinitions")
        for _ in range(2):
            u=ET.SubElement(defs,gate.NS+"UnitTest")
            ET.SubElement(u,gate.NS+"TestMethod",codeBase=str(self.testdll),adapterTypeName="executor://xunit/VsTestRunner3/netcore/")
        self.runtime={"runtimeOptions":{"tfm":"net11.0","frameworks":[{"name":"Microsoft.NETCore.App","version":"11.0.0"},{"name":"Microsoft.AspNetCore.App","version":"11.0.0"}]}}
    def test_owned_trx_path(self):
        gate.validate_test_binding(ET.tostring(self.trx),self.root)
    def test_wrong_framework_adapter_or_project_refused(self):
        for a,b in [(b"net11.0",b"net10.0"),(b"executor://xunit/VsTestRunner3/netcore/",b"executor://other"),(b"bin/Release",b"bin/Debug")]:
            with self.subTest(b=b),self.assertRaises(ValueError): gate.validate_test_binding(ET.tostring(self.trx).replace(a,b),self.root)
    def test_runtime_tfm_and_versions(self):
        gate.validate_runtime(self.runtime)
        for change in ("tfm","version","duplicate","missing"):
            bad=copy.deepcopy(self.runtime);o=bad["runtimeOptions"]
            if change=="tfm":o["tfm"]="net10.0"
            elif change=="version":o["frameworks"][0]["version"]="10.0.0"
            elif change=="duplicate":o["frameworks"]*=2
            else:o["frameworks"]=[]
            with self.subTest(case=change),self.assertRaises(ValueError):gate.validate_runtime(bad)
    def test_receipt_exact_hashes(self):
        data=b"wire bytes"; d=gate.digest(data);gate.require_hash(data,d)
        with self.assertRaises(ValueError):gate.require_hash(b"other",d)
    def test_only_reviewed_source_bound_test(self):
        gate.validate_source_inventory(gate.EXPECTED_TEST_SOURCE_HASH)
        with self.assertRaises(ValueError):gate.validate_source_inventory("0"*64)
