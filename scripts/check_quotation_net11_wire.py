"""Owned .NET 11 source-wire binding; independent of frozen raw-candidate lane."""
import argparse
from pathlib import Path
import os
import re
import sys
import xml.etree.ElementTree as ET
from check_quotation_candidate_wire import (
    digest, checked_path, read_file, object_file, hosted_context, git, oid,
    TEST_ASSEMBLY, CLASS, METHOD, WIRE_FINGERPRINTS, BOUNDARY, MAX_JSON,
    case_hash, validate_bytes,
)
from check_quotation_candidate_native import xml

NS = "{http://microsoft.com/schemas/VisualStudio/TeamTest/2010}"
TOOL = "QualificationOutcomeWireSource"
EXPECTED_TEST_SOURCE_HASH = "de94c9ef71db0f7279f0a07f3e44982daf43ff04c958521d7fc2a7751067bdba"
TEST_SOURCE = f"{TEST_ASSEMBLY}/Controllers/QualificationOutcomeWireSourceTests.cs"
SOURCES = (
    "Legacy.Maliev.QuotationService.Application/Models/QuotationModels.cs",
    "Legacy.Maliev.QuotationService.Api/Controllers/QuotationRequestsController.cs",
    "Legacy.Maliev.QuotationService.Api/Program.cs",
    f"tools/{TOOL}/QualificationOutcomeWire.cs",
    f"tools/{TOOL}/Program.cs",
    f"tools/{TOOL}/ChildStartObservation.cs",
    TEST_SOURCE,
)
ASSEMBLIES = {
    "Legacy.Maliev.QuotationService.Application": "Legacy.Maliev.QuotationService.Application",
    "Legacy.Maliev.QuotationService.Api": "Legacy.Maliev.QuotationService.Api",
    TOOL: f"tools/{TOOL}",
}
def require_hash(data, expected):
    if not isinstance(expected,str) or not re.fullmatch(r"[0-9a-f]{64}",expected) or digest(data)!=expected:
        raise ValueError("wire source or runtime hash differs")
def validate_source_inventory(value):
    if value != EXPECTED_TEST_SOURCE_HASH:
        raise ValueError("reviewed test source inventory differs")
def validate_test_binding(data, root):
    nodes=xml(data).findall(NS+"TestDefinitions/"+NS+"UnitTest/"+NS+"TestMethod")
    dll=root/TEST_ASSEMBLY/"bin/Release/net11.0"/(TEST_ASSEMBLY+".dll")
    if not nodes or any(Path(n.get("codeBase","")).absolute()!=dll or n.get("adapterTypeName")!="executor://xunit/VsTestRunner3/netcore/" for n in nodes):
        raise ValueError("owned net11 compiled TRX test binding differs")
def validate_runtime(value):
    options=value.get("runtimeOptions",{})
    if options.get("tfm")!="net11.0":
        raise ValueError("owned runtime target framework differs")
    frameworks=options.get("frameworks")
    if not isinstance(frameworks,list) or len(frameworks)!=2 or any(not isinstance(x,dict) or not isinstance(x.get("version"),str) or not re.fullmatch(r"11\.0\.[0-9]+",x["version"]) for x in frameworks) or {x.get("name") for x in frameworks}!={"Microsoft.NETCore.App","Microsoft.AspNetCore.App"}:
        raise ValueError("owned runtime framework set differs")
def verify(root, env):
    root=checked_path(root); head,run,attempt=hosted_context(root,env)
    tree=oid(git(root,"rev-parse","HEAD^{tree}").decode().strip())
    directory=checked_path(root/"TestResults/QualificationWire",root)
    if {x.name for x in directory.iterdir()}!={"empty.json","mixed.json","qualification-wire.trx","qualification-wire-receipt.json"}:
        raise ValueError("missing, stale or extra owned wire output")
    receipt,receipt_bytes=object_file(directory/"qualification-wire-receipt.json",root)
    if set(receipt)!={"schemaVersion","producer","head","tree","runId","runAttempt","boundary","cases","sources","assemblies","nativeResults"} or receipt["schemaVersion"]!=1 or type(receipt["schemaVersion"]) is not int or receipt["producer"]!="Legacy.Maliev.QuotationService" or receipt["head"]!=head or receipt["tree"]!=tree or receipt["runId"]!=run or receipt["runAttempt"]!=attempt or type(receipt["runAttempt"]) is not int or receipt["boundary"]!=BOUNDARY:
        raise ValueError("owned wire hosted receipt identity differs")
    snapshots={directory/"qualification-wire-receipt.json":receipt_bytes}
    def read(path,limit=MAX_JSON):
        data=read_file(path,root,limit);snapshots[path]=data;return data
    sources=receipt["sources"]
    if not isinstance(sources,list) or len(sources)!=len(SOURCES) or any(not isinstance(r,dict) or set(r)!={"path","sha256"} or r["path"] not in SOURCES for r in sources) or {r["path"] for r in sources}!=set(SOURCES):
        raise ValueError("owned source inventory differs")
    for row in sources:
        name=row["path"]; data=read(root/name)
        if data!=git(root,"show",head+":"+name):raise ValueError("native emission source differs from HEAD")
        require_hash(data,row["sha256"])
        if name==TEST_SOURCE:validate_source_inventory(digest(data.replace(b"\r\n",b"\n")))
    trx=read(directory/"qualification-wire.trx",4*MAX_JSON)
    if set(receipt["nativeResults"])!={"path","sha256"} or receipt["nativeResults"]["path"]!="qualification-wire.trx":
        raise ValueError("owned native result metadata differs")
    require_hash(trx,receipt["nativeResults"]["sha256"])
    spec={"className":CLASS,"methods":{METHOD:{"parameters":[{"name":"caseName","type":"string"}],"cases":[case_hash(["empty"]),case_hash(["mixed"])]}}}
    validate_bytes(trx,spec,"qualification-wire.trx");validate_test_binding(trx,root)
    cases=receipt["cases"]
    if not isinstance(cases,list) or len(cases)!=2 or [c["caseName"] for c in cases]!=["empty","mixed"]:raise ValueError("owned wire cases differ")
    for row in cases:
        name=row["caseName"];data=read(directory/(name+".json"))
        if set(row)!={"caseName","path","sha256","length","statusCode","contentType","camelCase","ignoreCondition","actualDtoType","actualMvcExecutorType"} or row["path"]!=name+".json" or (len(data),digest(data))!=WIRE_FINGERPRINTS[name] or row["length"]!=len(data) or type(row["length"]) is not int or row["statusCode"]!=200 or type(row["statusCode"]) is not int or row["contentType"]!="application/json; charset=utf-8" or row["camelCase"] is not True or row["ignoreCondition"]!="WhenWritingNull" or row["actualDtoType"]!="Legacy.Maliev.QuotationService.Application.Models.QualificationOutcomeReadback" or row["actualMvcExecutorType"]!="Microsoft.AspNetCore.Mvc.Infrastructure.SystemTextJsonResultExecutor":raise ValueError("owned wire byte or serializer receipt differs")
        require_hash(data,row["sha256"])
    assemblies=receipt["assemblies"]
    if not isinstance(assemblies,list) or len(assemblies)!=3 or any(not isinstance(r,dict) or set(r)!={"name","sha256"} for r in assemblies) or {r["name"] for r in assemblies}!=set(ASSEMBLIES):raise ValueError("owned loaded assembly inventory differs")
    for row in assemblies:
        name=row["name"]
        for path in {root/ASSEMBLIES[name]/"bin/Release/net11.0"/(name+".dll"),root/f"tools/{TOOL}/bin/Release/net11.0"/(name+".dll")}:
            require_hash(read(path,64*MAX_JSON),row["sha256"])
    for project,name in ((TEST_ASSEMBLY,TEST_ASSEMBLY),(f"tools/{TOOL}",TOOL)):
        path=root/project/"bin/Release/net11.0"/(name+".runtimeconfig.json")
        import json
        validate_runtime(json.loads(read(path)))
    hosted_context(root,env)
    if any(read_file(path,root,64*MAX_JSON)!=data for path,data in snapshots.items()):
        raise ValueError("owned wire evidence changed during validation")
    print("Exact net11 owned source-wire evidence bound to hosted HEAD/runtime and reviewed cases.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--candidate",type=Path,required=True);a=p.parse_args()
    if sys.platform!="linux" or os.environ.get("GITHUB_ACTIONS")!="true":raise ValueError("actual hosted Linux required")
    verify(a.candidate,os.environ)
if __name__=="__main__": main()
