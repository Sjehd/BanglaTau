from __future__ import annotations

from banglatau.paths import domains_dir, repo_root, results_dir


def test_repo_root_contains_pyproject():
    assert (repo_root() / "pyproject.toml").exists()


def test_domains_dir_default():
    assert domains_dir() == repo_root() / "domains"
    assert (domains_dir() / "mfs").is_dir()


def test_results_dir_default():
    assert results_dir() == repo_root() / "results"


def test_env_override_domains(monkeypatch, tmp_path):
    monkeypatch.setenv("BANGLATAU_DOMAINS", str(tmp_path))
    assert domains_dir() == tmp_path.resolve()


def test_env_override_results(monkeypatch, tmp_path):
    monkeypatch.setenv("BANGLATAU_RESULTS", str(tmp_path))
    assert results_dir() == tmp_path.resolve()
