"""Regression tests for should_ignore path matching (RF-215).

Root cause of the macOS 3.12 failure in Actions run 48986736329 (job
150671846858): should_ignore used substring matching, so the random pytest
temp dir 'tmp31cujenv' (contains 'env') caused every file in the temp repo
to be ignored and detect_languages returned {}.
"""

from pathlib import Path

import pytest

from languages import detect_languages, should_ignore


class TestSubstringLookalikesNotIgnored:
    """Paths that merely contain a pattern as a substring must not be ignored."""

    @pytest.mark.parametrize("p", [
        "/private/var/folders/jn/h2s6tv791h76hrvb66f711gm0000gn/T/tmp31cujenv/config.json",
        "/tmp/environments/demo/app.py",
        "/home/user/devel/project/main.py",
        "/work/inventory/notes.txt",
        "/repo/buildtools/src/gen.py",
    ])
    def test_lookalike_paths_not_ignored(self, p):
        assert should_ignore(Path(p)) is False

    def test_detect_languages_in_env_suffixed_dir(self, tmp_path):
        repo = tmp_path / "tmp31cujenv"
        repo.mkdir()
        (repo / "config.json").write_text('{"name": "test", "version": "1.0.0"}')
        languages = detect_languages(repo)
        assert 'json' in languages
        assert 'config.json' in [f.name for f in languages['json']]


class TestIntendedExclusionsPreserved:
    """Every documented exclusion in IGNORE_PATTERNS must still hold."""

    @pytest.mark.parametrize("p", [
        "/repo/.git/HEAD",
        "/repo/.github/workflows/test.yml",
        "/repo/__pycache__/mod.cpython-312.pyc",
        "/repo/node_modules/left-pad/index.js",
        "/repo/.venv/lib/python3.12/site-packages/x.py",
        "/repo/venv/lib/x.py",
        "/repo/env/lib/x.py",
        "/repo/build/output.o",
        "/repo/dist/bundle.js",
        "/repo/target/debug/bin",
        "/repo/.pytest_cache/v/cache/lastfailed",
        "/repo/.coverage",
        "/repo/.DS_Store",
        "/repo/sub/.hidden/file.py",
    ])
    def test_named_exclusions(self, p):
        assert should_ignore(Path(p)) is True

    @pytest.mark.parametrize("p", [
        "/repo/mod.pyc",
        "/repo/mod.pyo",
        "/repo/app.log",
    ])
    def test_glob_exclusions(self, p):
        # Documented intent of the '*.pyc' / '*.pyo' / '*.log' patterns;
        # inert under the old substring matching.
        assert should_ignore(Path(p)) is True


class TestEnvFileProtection:
    """Secret-bearing env files must stay excluded regardless of component
    matching. Before the substring fix, 'config.env' was excluded only
    incidentally (it contains 'env'); this guard makes it deliberate."""

    @pytest.mark.parametrize("p", [
        "/repo/.env",
        "/repo/.env.production",
        "/repo/config.env",
        "/repo/secrets.env",
        "/repo/sub/dir/prod.env",
    ])
    def test_env_files_ignored(self, p):
        assert should_ignore(Path(p)) is True

    def test_env_files_never_detected(self, tmp_path):
        (tmp_path / "config.env").write_text("SYNTHETIC=1")
        (tmp_path / ".env").write_text("SYNTHETIC=2")
        (tmp_path / "app.py").write_text("print('hi')")
        languages = detect_languages(tmp_path)
        visible = [f.name for files in languages.values() for f in files]
        assert visible == ['app.py']
