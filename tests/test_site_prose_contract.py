import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_links.py"
_REPO_ROOT = _SCRIPT.parents[1]
_SPEC = importlib.util.spec_from_file_location("check_site_links", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_links = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_links)


def test_current_prose_contract_scans_scripts_but_not_archives(tmp_path: Path) -> None:
    benign_script = tmp_path / "scripts" / "instrument.py"
    stale_script = tmp_path / "scripts" / "demo.py"
    archived_plan = tmp_path / "docs" / "plans" / "old.md"
    benign_script.parent.mkdir(parents=True)
    archived_plan.parent.mkdir(parents=True)
    benign_script.write_text(
        '"""Measure physical oscillator jitter.\n\n'
        "Historical comparison: retired resampling jitter changed targets.\n"
        '"""\n',
        encoding="utf-8",
    )
    stale_script.write_text('"""Set jitter_tau for inference."""\n', encoding="utf-8")
    archived_plan.write_text("jitter_tau is historical\n", encoding="utf-8")
    clip_script = tmp_path / "scripts" / "clips.py"
    clip_script.write_text('"""Draw with clocks._clips."""\n', encoding="utf-8")
    old_command_script = tmp_path / "scripts" / "old_command.py"
    old_command = "clocks." + "_" + "cli"
    old_command_script.write_text(f'"""Run {old_command}."""\n', encoding="utf-8")

    assert check_site_links._prose_claim_failures(tmp_path) == [
        "scripts/demo.py: 'jitter_tau' (tempered SMC replaced annealed jitter)",
        "scripts/old_command.py: '_cli' "
        "(demo entry points are packaged beneath clocks._demos)",
    ]


def test_repository_current_prose_contract_is_clean() -> None:
    assert check_site_links._prose_claim_failures(_REPO_ROOT) == []


def test_prose_contract_catches_line_wrapped_stale_claims(tmp_path: Path) -> None:
    page = tmp_path / "site" / "method" / "page.qmd"
    page.parent.mkdir(parents=True)
    page.write_text(
        "The filter chooses the largest next\nexponent.\n\n"
        "All normalization is\n  done in log space.\n\n"
        "ESS says how many particles are meaningfully\n  alive.\n",
        encoding="utf-8",
    )
    assert check_site_links._prose_claim_failures(tmp_path) == [
        "site/method/page.qmd: 'the largest next exponent' "
        "(ESS need not be monotonic; the exponent meets the target)",
        "site/method/page.qmd: 'all normalization is done in log space' "
        "(weights are stored as binary64 between stages)",
        "site/method/page.qmd: 'meaningfully alive' "
        "(ESS measures how evenly weight is spread; it cannot see duplicates)",
    ]


def test_prose_contract_catches_retired_page_8_claims(tmp_path: Path) -> None:
    page = tmp_path / "site" / "story" / "page.qmd"
    page.parent.mkdir(parents=True)
    page.write_text(
        "The figure sets each\nrun's errors against the spread.\n\n"
        "The line marks the noise of one\nobservation.\n",
        encoding="utf-8",
    )
    failures = check_site_links._prose_claim_failures(tmp_path)
    assert len(failures) == 2
    assert any("sets each run's errors against the spread" in f for f in failures)
    assert any("noise of one observation" in f for f in failures)


def test_link_contract_includes_page_8_population_uncertainty() -> None:
    assert (
        "content",
        "story/gravitational-echolocation.html",
        "reproduce/reproducibility.html",
        "sec-population-uncertainty",
    ) in check_site_links.CONTRACT
