"""Valid release and reproduction documents, built without running inference."""

import copy
import json

from clocks._population_study import score
from clocks._reliability import generate_release_manifest

MANIFEST = generate_release_manifest()
REVISION = "0123456789abcdef0123456789abcdef01234567"
OTHER_REVISION = "fedcba9876543210fedcba9876543210fedcba98"
ENVIRONMENT = {
    "python": "3.12.0",
    "numpy": "2.0.0",
    "scipy": "1.14.0",
    "os": "Darwin",
    "os_release": "25.0.0",
    "machine": "arm64",
}


def case_record(manifest_case, passes: bool) -> dict:
    """A consistent record: a passing mean sits 0.25 off, a failing one 2.0."""
    x, y, z = manifest_case["position"]
    mean = [x + (0.25 if passes else 2.0), y, z, manifest_case["mass"] + 0.01]
    position_error, mass_error, passed = score(
        mean, manifest_case["position"], manifest_case["mass"], MANIFEST["acceptance"]
    )
    assert passed is passes
    return {
        "case_id": manifest_case["case_id"],
        "case_index": manifest_case["case_index"],
        "stratum_index": manifest_case["stratum_index"],
        "range_r": manifest_case["range_r"],
        "mass": manifest_case["mass"],
        "mean": mean,
        "position_error": position_error,
        "mass_error": mass_error,
        "passed": passed,
        "scenario_passed": passed,
    }


def document(status: str, cases: list, revision: str = REVISION) -> dict:
    return {
        "schema_version": 1,
        "study": "echolocation_population",
        "study_version": 1,
        "status": status,
        "manifest_semantic_sha256": MANIFEST["semantic_sha256"],
        "generating_revision": revision,
        "controls": json.loads(json.dumps(dict(MANIFEST["controls"]))),
        "acceptance": json.loads(json.dumps(dict(MANIFEST["acceptance"]))),
        "environment": dict(ENVIRONMENT),
        "cases": cases,
    }


def release_document(passes=lambda case_index: case_index % 2 == 0) -> dict:
    """A release; ``passes`` maps a case index to its verdict."""
    cases = [case_record(c, passes(c["case_index"])) for c in MANIFEST["cases"]]
    return document("release", cases)


def reproduction_document(release: dict, indices: list[int]) -> dict:
    cases = [copy.deepcopy(release["cases"][i]) for i in indices]
    return document("reproduction", cases, OTHER_REVISION)


def encode(doc: dict) -> bytes:
    return json.dumps(doc).encode()


def stratum_passes(counts: tuple[int, ...], offset: int = 0):
    """``passes`` giving ``counts[s]`` passes in stratum s, from ``offset`` on."""

    def passes(case_index: int) -> bool:
        stratum, within = divmod(case_index, 64)
        return (within - offset) % 64 < counts[stratum]

    return passes
