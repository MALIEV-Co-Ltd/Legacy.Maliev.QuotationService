"""Synthetic full normal-owned receipt fixture. No real binary, hosted run or native claim."""
import contextlib
import copy
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import uuid
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).parents[1]))
import check_quotation_net11_wire as gate
from check_c821_focused_results import COUNTERS
from materialize_quotation_candidate import REPOSITORY

class OwnedWireFixture(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repository=Path(__file__).parents[2]
        self.directory=self.root/"TestResults/QualificationWire"
        self.directory.mkdir(parents=True)
        self.src=[]
        for name in gate.SOURCES:
            data=(self.repository/name).read_bytes();self.write(name,data)
            self.src.append({"path":name,"sha256":gate.digest(data)})
        self.git("init","-q");self.git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","add",".")
        self.git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","synthetic source fixture")
        self.head=self.git("rev-parse","HEAD").strip();self.tree=self.git("rev-parse","HEAD^{tree}").strip()
        self.env={"GITHUB_WORKSPACE":str(self.root),"GITHUB_SHA":self.head,"GITHUB_RUN_ID":"1","GITHUB_RUN_ATTEMPT":"1","GITHUB_REPOSITORY":REPOSITORY}
        self.assemblies=[]
        for name,project in gate.ASSEMBLIES.items():
            data=("SYNTHETIC BINARY "+name).encode();self.assemblies.append({"name":name,"sha256":gate.digest(data)})
            for p in {f"{project}/bin/Release/net11.0/{name}.dll",f"tools/{gate.TOOL}/bin/Release/net11.0/{name}.dll"}:self.write(p,data)
        runtime={"runtimeOptions":{"tfm":"net11.0","frameworks":[{"name":"Microsoft.NETCore.App","version":"11.0.0"},{"name":"Microsoft.AspNetCore.App","version":"11.0.0"}]}}
        for p,n in ((gate.TEST_ASSEMBLY,gate.TEST_ASSEMBLY),(f"tools/{gate.TOOL}",gate.TOOL)):
            self.write(f"{p}/bin/Release/net11.0/{n}.runtimeconfig.json",json.dumps(runtime).encode())
        texts=re.findall(r'"""(.*?)"""',(self.repository/gate.TEST_SOURCE).read_text(),re.S)
        self.assertEqual(len(texts),2)
        cases=[]
        for name,t in zip(("empty","mixed"),texts):
            data=t.encode();(self.directory/(name+".json")).write_bytes(data)
            cases.append({"caseName":name,"path":name+".json","sha256":gate.digest(data),"length":len(data),"statusCode":200,"contentType":"application/json; charset=utf-8","camelCase":True,"ignoreCondition":"WhenWritingNull","actualDtoType":"Legacy.Maliev.QuotationService.Application.Models.QualificationOutcomeReadback","actualMvcExecutorType":"Microsoft.AspNetCore.Mvc.Infrastructure.SystemTextJsonResultExecutor"})
        ns=gate.NS;trx=ET.Element(ns+"TestRun");defs=ET.SubElement(trx,ns+"TestDefinitions");res=ET.SubElement(trx,ns+"Results");entries=ET.SubElement(trx,ns+"TestEntries")
        for name in ("empty","mixed"):
            case,execution=str(uuid.uuid4()),str(uuid.uuid4())
            u=ET.SubElement(defs,ns+"UnitTest",id=case,name=gate.CLASS+"."+gate.METHOD)
            ET.SubElement(u,ns+"Execution",id=execution)
            ET.SubElement(u,ns+"TestMethod",name=gate.METHOD,className=gate.CLASS,codeBase=str(self.root/gate.TEST_ASSEMBLY/"bin/Release/net11.0"/(gate.TEST_ASSEMBLY+".dll")),adapterTypeName="executor://xunit/VsTestRunner3/netcore/")
            ET.SubElement(res,ns+"UnitTestResult",testId=case,executionId=execution,testName=gate.CLASS+"."+gate.METHOD+'(caseName: "'+name+'")',outcome="Passed")
            ET.SubElement(entries,ns+"TestEntry",testId=case,executionId=execution,testListId=str(uuid.uuid4()))
        summary=ET.SubElement(trx,ns+"ResultSummary",outcome="Completed")
        ET.SubElement(summary,ns+"Counters",**{k:"2" if k in ("total","executed","passed") else "0" for k in COUNTERS})
        data=ET.tostring(trx);(self.directory/"qualification-wire.trx").write_bytes(data)
        self.receipt={"schemaVersion":1,"producer":"Legacy.Maliev.QuotationService","head":self.head,"tree":self.tree,"runId":"1","runAttempt":1,"boundary":gate.BOUNDARY,"cases":cases,"sources":self.src,"assemblies":self.assemblies,"nativeResults":{"path":"qualification-wire.trx","sha256":gate.digest(data)}}
        self.receipt_path=self.directory/"qualification-wire-receipt.json";self.save()
    def git(self,*args):return subprocess.check_output(["git","-C",str(self.root),*args],text=True)
    def write(self,relative,data):
        p=self.root/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    def save(self,receipt=None):self.receipt_path.write_text(json.dumps(self.receipt if receipt is None else receipt))
    def verify(self,env=None):
        with contextlib.redirect_stdout(io.StringIO()):gate.verify(self.root,self.env if env is None else env)
    def test_complete_owned_synthetic_fixture(self):self.verify()
    def test_host_commit_tree_and_receipt_mutations_fail(self):
        for k,v in (("head","1"*40),("tree","2"*40),("runAttempt",True),("runId","2"),("boundary","invented"),("schemaVersion",True)):
            bad=copy.deepcopy(self.receipt);bad[k]=v;self.save(bad)
            with self.subTest(k=k),self.assertRaises(ValueError):self.verify()
        self.save()
        with self.assertRaises(ValueError):self.verify({**self.env,"GITHUB_REPOSITORY":"other/repo"})
    def test_source_binary_runtime_or_wire_substitution_fails(self):
        paths=[self.root/gate.TEST_SOURCE,self.directory/"empty.json",self.root/f"tools/{gate.TOOL}/bin/Release/net11.0/{gate.TOOL}.dll",self.root/f"{gate.TEST_ASSEMBLY}/bin/Release/net11.0/{gate.TEST_ASSEMBLY}.runtimeconfig.json"]
        for p in paths:
            original=p.read_bytes();p.write_bytes(original.replace(b"net11.0",b"net10.0") if b"net11.0" in original else b"substitution")
            with self.subTest(p=p.name),self.assertRaises(ValueError):self.verify()
            p.write_bytes(original)
    def test_missing_extra_and_malformed_case_fail(self):
        p=self.directory/"extra.json";p.write_text("{}")
        with self.assertRaises(ValueError):self.verify()
        p.unlink()
        bad=copy.deepcopy(self.receipt);bad["cases"][0]["statusCode"]=True;self.save(bad)
        with self.assertRaises(ValueError):self.verify()
        self.save()
        old=self.directory/"mixed.json";old.unlink()
        with self.assertRaises(ValueError):self.verify()
    def test_rehashed_old_trx_path_still_fails(self):
        p=self.directory/"qualification-wire.trx";data=p.read_bytes().replace(b"net11.0",b"net10.0");p.write_bytes(data)
        bad=copy.deepcopy(self.receipt);bad["nativeResults"]["sha256"]=gate.digest(data);self.save(bad)
        with self.assertRaises(ValueError):self.verify()
