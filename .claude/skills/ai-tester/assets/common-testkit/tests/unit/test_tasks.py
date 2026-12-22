import textwrap

import pytest

from common_testkit.tasks import apply_task_gates, implemented_tasks, source_dirs

pytest_plugins = ["pytester"]


def test_implemented_tasks_reads_docstring_markers(tmp_path):
    (tmp_path / "a.py").write_text('"""Mod.\n\nImplements: T-001, T-012, FR-EXT-01\n"""\n')
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.py").write_text('"""Implements: T-034"""\n')
    (tmp_path / "c.py").write_text("x = 'T-099 is mentioned but not implemented'\n")
    (tmp_path / "d.py").write_text('"""Docs mention ``Implements: T-017`` mid-line."""\n')
    assert implemented_tasks(tmp_path) == {"T-001", "T-012", "T-034"}


def test_source_dirs_are_app_and_library_src_without_the_testkit(tmp_path):
    for lib in ("common-api", "common-testkit"):
        (tmp_path / "libs" / lib / "src").mkdir(parents=True)
    assert source_dirs(tmp_path, "svc") == [tmp_path / "apps/svc/src", tmp_path / "libs/common-api/src"]


def test_unimplemented_tasks_skip_and_implemented_ones_run(pytester):
    pytester.makeini("[pytest]\nasyncio_default_fixture_loop_scope = function\nmarkers =\n    needs_task(*ids): gate\n")
    pytester.makeconftest(
        textwrap.dedent(
            """
            from common_testkit.tasks import apply_task_gates

            def pytest_collection_modifyitems(config, items):
                apply_task_gates(items, {"T-001"})
            """
        )
    )
    pytester.makepyfile(
        textwrap.dedent(
            """
            import pytest

            @pytest.mark.needs_task("T-001")
            def test_built():
                pass

            @pytest.mark.needs_task("T-001", "T-017")
            def test_waiting():
                pass

            def test_plain():
                pass
            """
        )
    )
    result = pytester.runpytest("-rs")
    result.assert_outcomes(passed=2, skipped=1)
    result.stdout.fnmatch_lines(["*waits for T-017*"])


def test_apply_returns_number_skipped():
    assert apply_task_gates([], set()) == 0


@pytest.mark.parametrize("ids", [("T-1",), ()])
def test_marker_without_valid_ids_is_harmless(ids):
    assert apply_task_gates([], set(ids)) == 0
