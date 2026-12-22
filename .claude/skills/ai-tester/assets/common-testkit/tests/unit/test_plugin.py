import textwrap

from common_testkit.plugin import use_case_of

pytest_plugins = ["pytester"]


def test_use_case_comes_from_the_qe_path(tmp_path):
    test_file = tmp_path / "qe" / "e2e" / "svc" / "tests" / "test_x.py"
    assert use_case_of(test_file) == (tmp_path, "svc")
    assert use_case_of(tmp_path / "apps" / "svc" / "tests" / "unit" / "test_x.py") is None


def test_gates_apply_to_qe_suites_without_a_conftest(pytester, monkeypatch):
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    root = pytester.path
    (root / "uv.lock").write_text("")
    src = root / "apps" / "svc" / "src" / "svc"
    src.mkdir(parents=True)
    (src / "__init__.py").write_text('"""Svc.\n\nImplements: T-001\n"""\n')
    pytester.makeini("[pytest]\nasyncio_default_fixture_loop_scope = function\nmarkers =\n    needs_task(*ids): gate\n")
    suite = root / "qe" / "e2e" / "svc" / "tests"
    suite.mkdir(parents=True)
    (suite / "test_gate.py").write_text(
        textwrap.dedent(
            """
            import pytest

            @pytest.mark.needs_task("T-001")
            def test_ready():
                pass

            @pytest.mark.needs_task("T-002")
            def test_waiting():
                pass
            """
        )
    )
    result = pytester.runpytest(str(suite), "-rs")
    result.assert_outcomes(passed=1, skipped=1)
    result.stdout.fnmatch_lines(["*waits for T-002*"])
