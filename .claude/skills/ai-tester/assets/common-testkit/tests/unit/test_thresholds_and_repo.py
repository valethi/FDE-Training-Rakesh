import pytest

from common_testkit import app_dir, check_thresholds, load_thresholds, repo_root


def test_thresholds_load_and_report_violations(tmp_path):
    f = tmp_path / "thresholds.yaml"
    f.write_text(
        "thresholds:\n"
        "  - {metric: http_p95_ms, max: 30000, source: NFR-03}\n"
        "  - {metric: success_rate, min: 0.995, source: NFR-12}\n"
        "  - {metric: rps, min: 1, source: NFR-04}\n"
    )
    ts = load_thresholds(f)
    violations = check_thresholds(ts, {"http_p95_ms": 31000, "success_rate": 0.999})
    assert [str(v) for v in violations] == [
        "http_p95_ms (NFR-03) must be <= 30000, measured 31000",
        "rps (NFR-04) must be >= 1, measured None",
    ]
    assert check_thresholds(ts, {"http_p95_ms": 1, "success_rate": 1, "rps": 2}) == []


def test_threshold_needs_exactly_one_bound(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("thresholds:\n  - {metric: m, source: NFR-1}\n")
    with pytest.raises(ValueError, match="exactly one"):
        load_thresholds(f)
    f.write_text("")
    assert load_thresholds(f) == []


def test_repo_and_app_discovery(tmp_path):
    (tmp_path / "uv.lock").write_text("")
    (tmp_path / "apps" / "svc").mkdir(parents=True)
    deep = tmp_path / "qe" / "e2e" / "svc"
    deep.mkdir(parents=True)
    assert repo_root(deep) == tmp_path
    assert app_dir("svc", deep) == tmp_path / "apps" / "svc"
    with pytest.raises(FileNotFoundError):
        app_dir("missing", deep)
    with pytest.raises(FileNotFoundError):
        repo_root(tmp_path.parent.parent)
