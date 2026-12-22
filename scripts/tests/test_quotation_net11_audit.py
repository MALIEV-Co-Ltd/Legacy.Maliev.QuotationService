"""Synthetic controls for the owned runtime successor; never actual audit evidence."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1]))
import check_quotation_net11_audit as gate

class Net11AuditTests(unittest.TestCase):
    def setUp(self):
        self.p = Path("owned.csproj").resolve()
        self.graph = {"version": 1, "parameters": "--include-transitive", "projects": [{"path": str(self.p), "frameworks": [{"framework": "net11.0", "topLevelPackages": [{"id":"Example","resolvedVersion":"1.0.0"}]}]}]}
        self.audit = {"version": 1, "parameters": "--vulnerable --include-transitive", "sources": ["https://api.nuget.org/v3/index.json"], "projects": [{"path":str(self.p)}]}
    def test_exact_clean_sparse_with_net11_graph(self):
        gate.validate_audit(self.audit, [self.p], resolved_graph=self.graph)
    def test_old_framework_refused(self):
        bad = copy.deepcopy(self.graph); bad["projects"][0]["frameworks"][0]["framework"] = "net10.0"
        with self.assertRaises(ValueError): gate.validate_audit(self.audit,[self.p],resolved_graph=bad)
    def test_explicit_old_audit_framework_refused(self):
        bad = copy.deepcopy(self.audit);bad["projects"][0]["frameworks"] = [{"framework":"net10.0"}]
        with self.assertRaises(ValueError): gate.validate_audit(bad,[self.p],resolved_graph=self.graph)
    def test_vulnerable_or_unavailable_evidence_refused(self):
        for mutation in ("NU1900","NU1903"):
            bad=copy.deepcopy(self.audit);bad["warnings"]=[mutation]
            with self.subTest(mutation=mutation),self.assertRaises(ValueError): gate.validate_audit(bad,[self.p],resolved_graph=self.graph)
    def test_duplicate_mixed_or_wrong_project_refused(self):
        for case in ("duplicate","mixed","wrong"):
            bad=copy.deepcopy(self.graph)
            if case=="duplicate": bad["projects"]*=2
            elif case=="mixed": bad["projects"][0]["frameworks"].append({"framework":"net10.0"})
            else: bad["projects"][0]["path"]="other.csproj"
            with self.subTest(case=case),self.assertRaises(ValueError): gate.validate_audit(self.audit,[self.p],resolved_graph=bad)
    def test_wrong_feed_refused(self):
        bad=copy.deepcopy(self.audit);bad["sources"]=["https://unverified.invalid/index.json"]
        with self.assertRaises(ValueError): gate.validate_audit(bad,[self.p],resolved_graph=self.graph)
    def test_sparse_requires_independent_graph(self):
        with self.assertRaises(ValueError): gate.validate_audit(self.audit,[self.p])
    def test_assets_must_bind_owned_project_and_net11(self):
        assets={"project":{"restore":{"projectPath":str(self.p),"originalTargetFrameworks":["net11.0"],"sources":{"https://api.nuget.org/v3/index.json":{}}},"frameworks":{"net11.0":{}}},"targets":{"net11.0":{}}}
        gate.validate_owned_assets(assets,self.p)
        for case in ("old","wrong","missing","mixed"):
            bad=copy.deepcopy(assets)
            if case=="old": bad["project"]["restore"]["originalTargetFrameworks"]=["net10.0"]
            elif case=="wrong": bad["project"]["restore"]["projectPath"]="other.csproj"
            elif case=="missing": bad["targets"]={}
            else: bad["project"]["frameworks"]["net10.0"]={}
            with self.subTest(case=case),self.assertRaises(ValueError): gate.validate_owned_assets(bad,self.p)
