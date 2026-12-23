"""Owned .NET 11 audit successor, preserving the frozen .NET 10 historical lane.

Audit validation routines are the reviewed historical implementation with only the
required framework changed. The original script remains byte-identical; use this
successor solely for actual owned net11 solution evidence. Synthetic controls aren't
native audit receipts.
"""
import argparse
import json
from pathlib import Path
import shlex
from check_quotation_candidate_native import xml

def validate_resolved_graph(report, expected_projects):
    if (not isinstance(report, dict) or type(report.get("version")) is not int or report["version"] != 1
            or not isinstance(report.get("parameters"), str)
            or report["parameters"].split() != ["--include-transitive"]
            or not isinstance(report.get("projects"), list)):
        raise ValueError("missing original full transitive package graph")
    actual = []
    for project in report["projects"]:
        if not isinstance(project, dict) or not isinstance(project.get("path"), str) or not project["path"]:
            raise ValueError("resolved graph project identity missing")
        frameworks = project.get("frameworks")
        if (not isinstance(frameworks, list) or len(frameworks) != 1
                or not isinstance(frameworks[0], dict) or frameworks[0].get("framework") != "net11.0"):
            raise ValueError("resolved graph framework identity differs")
        for key in ("topLevelPackages", "transitivePackages"):
            if key not in frameworks[0]:
                continue
            rows = frameworks[0][key]
            if (not isinstance(rows, list) or any(not isinstance(row, dict)
                    or any(not isinstance(row.get(field), str) or not row[field]
                           for field in ("id", "resolvedVersion")) for row in rows)):
                raise ValueError("malformed resolved package rows")
            if len({row["id"].lower() for row in rows}) != len(rows):
                raise ValueError("duplicate resolved package identity")
        actual.append(Path(project["path"]).resolve())
    if len(actual) != len(set(actual)) or set(actual) != set(expected_projects):
        raise ValueError("resolved graph project set differs")
    def check(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("vulnerabilities", "errors", "problems", "warnings") and (not isinstance(value, list) or value):
                    raise ValueError("resolved graph contains unavailable or unsafe evidence")
                check(value)
        elif isinstance(node, list):
            for child in node:
                check(child)
    check(report)
    return set(actual)


def validate_audit(report, expected_projects, allowed_sources=None, resolved_graph=None):
    allowed_sources = allowed_sources or {"https://api.nuget.org/v3/index.json"}
    if type(report.get("version")) is not int or report["version"] != 1 or not isinstance(report.get("projects"), list):
        raise ValueError("missing resolved audit graph")
    parameters = report.get("parameters")
    if not isinstance(parameters, str) or not {"--vulnerable", "--include-transitive"} <= set(shlex.split(parameters)):
        raise ValueError("audit must include vulnerable transitive package scope")
    sources = report.get("sources")
    if not isinstance(sources, list) or not sources or any(not isinstance(source, str) or not source for source in sources):
        raise ValueError("missing/malformed actual audit sources")
    sources = [source.rstrip("/") for source in sources]
    if len(sources) != len(set(sources)) or not set(sources) <= allowed_sources or "https://api.nuget.org/v3/index.json" not in sources:
        raise ValueError("unexpected or unavailable vulnerability feed")
    def check(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("topLevelPackages", "transitivePackages", "vulnerabilities", "errors", "problems", "warnings"):
                    if not isinstance(value, list) or value:
                        raise ValueError("audit has affected rows, malformed collections or unavailable evidence")
                check(value)
        elif isinstance(node, list):
            for child in node:
                check(child)
    check(report)
    resolved = validate_resolved_graph(resolved_graph, expected_projects) if resolved_graph is not None else set()
    actual = []
    for project in report["projects"]:
        if not isinstance(project, dict):
            raise ValueError("malformed audit project")
        path = project.get("path")
        frameworks = project.get("frameworks")
        if not isinstance(path, str) or not path:
            raise ValueError("audit project identity missing")
        if "frameworks" not in project:
            if Path(path).resolve() not in resolved:
                raise ValueError("sparse clean audit requires original full graph")
            actual.append(Path(path).resolve())
            continue
        if not isinstance(frameworks, list) or len(frameworks) != 1:
            raise ValueError("audit framework malformed")
        if not isinstance(frameworks[0], dict) or frameworks[0].get("framework") != "net11.0":
            raise ValueError("audit framework identity mismatch")
        actual.append(Path(path).resolve())
    if len(actual) != len(set(actual)) or set(actual) != set(expected_projects):
        raise ValueError("audit project graph differs from exact solution")


def validate_restore_sources(assets, expected):
    sources = assets.get("project", {}).get("restore", {}).get("sources")
    if not isinstance(sources, dict) or {source.rstrip("/") for source in sources} != expected:
        raise ValueError("resolved restore feed set differs from reviewed source graph")


def validate_empty_stderr(path):
    if not path.is_file() or path.stat().st_size:
        raise ValueError("missing or nonempty audit stderr evidence")



# Exact current owned solution inventory; do not silently accept historical fixtures
# or a subset selected by a generated report.
OWNED_PROJECTS = (
    'Legacy.Maliev.QuotationService.Api/Legacy.Maliev.QuotationService.Api.csproj',
    'Legacy.Maliev.QuotationService.Application/Legacy.Maliev.QuotationService.Application.csproj',
    'Legacy.Maliev.QuotationService.Data/Legacy.Maliev.QuotationService.Data.csproj',
    'Legacy.Maliev.QuotationService.Domain/Legacy.Maliev.QuotationService.Domain.csproj',
    'Legacy.Maliev.QuotationService.MigrationRunner/Legacy.Maliev.QuotationService.MigrationRunner.csproj',
    'Legacy.Maliev.QuotationService.Tests/Legacy.Maliev.QuotationService.Tests.csproj',
    'tools/InvoiceCompletionProducerAcceptance/InvoiceCompletionProducerAcceptance.csproj',
    'tools/QualificationOutcomeWireSource/QualificationOutcomeWireSource.csproj',
    'tools/HostedStorageFrontHost/HostedStorageFrontHost.csproj',
    'tools/HostedStorageFront.Tests/HostedStorageFront.Tests.csproj',
    'tools/FinancialCompletionEvidence.Tests/FinancialCompletionEvidence.Tests.csproj',
    'tools/HostedProcessStartObserver/HostedProcessStartObserver.csproj',
    'tools/HostedProcessStartObserver.Tests/HostedProcessStartObserver.Tests.csproj',
)

def validate_owned_assets(assets, expected_project):
    validate_restore_sources(assets, {"https://api.nuget.org/v3/index.json"})
    project = assets.get("project", {})
    restore = project.get("restore", {})
    actual_path = restore.get("projectPath")
    if (not isinstance(actual_path, str) or Path(actual_path).resolve() != expected_project.resolve()
            or restore.get("originalTargetFrameworks") != ["net11.0"]
            or not isinstance(project.get("frameworks"), dict) or set(project["frameworks"]) != {"net11.0"}
            or not isinstance(assets.get("targets"), dict) or set(assets["targets"]) != {"net11.0"}):
        raise ValueError("owned assets identity/framework differs from net11.0")
    if any(assets.get(key) for key in ("logs", "warnings", "errors")):
        raise ValueError("owned assets contain warning/error evidence")

def exact_owned_projects(root):
    solution = xml((root / "Legacy.Maliev.QuotationService.slnx").read_bytes())
    paths = [p.attrib["Path"] for p in solution.findall("Project")]
    if len(paths) != len(set(paths)) or set(paths) != set(OWNED_PROJECTS):
        raise ValueError("owned solution project inventory differs")
    result = []
    for name in OWNED_PROJECTS:
        p = root / name
        tfm = xml(p.read_bytes()).findall("./PropertyGroup/TargetFramework")
        if len(tfm) != 1 or tfm[0].text != "net11.0":
            raise ValueError("owned project did not target net11.0")
        result.append(p.resolve(strict=True))
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    root = args.candidate.resolve(strict=True)
    expected = exact_owned_projects(root)
    for project in expected:
        assets = json.loads((project.parent / "obj/project.assets.json").read_text())
        validate_owned_assets(assets, project)
    directory = root / "TestResults/CandidateNativeNet11"
    validate_empty_stderr(directory / "package-audit.stderr.log")
    validate_empty_stderr(directory / "package-graph.stderr.log")
    graph = json.loads((directory / "package-graph.json").read_text())
    validate_audit(json.loads((directory / "package-audit.json").read_text()), expected, resolved_graph=graph)
    print("Exact owned net11.0 solution audit passes.")

if __name__ == "__main__":
    main()
