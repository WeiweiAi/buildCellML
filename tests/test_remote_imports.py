"""Models whose imports live on a web server (no real network access here)."""

import urllib.error

import pytest

import cellml.analyser
from cellml import analyse_model_full, download_model, flatten_model, parse_model

ROOT = "https://example.org/work/"
MAIN = """<?xml version="1.0" encoding="UTF-8"?>
<model xmlns="http://www.cellml.org/cellml/2.0#" xmlns:xlink="http://www.w3.org/1999/xlink" name="main">
  <import xlink:href="../lib/middle.cellml">
    <component name="membrane" component_ref="membrane"/>
  </import>
</model>
"""
MIDDLE = """<?xml version="1.0" encoding="UTF-8"?>
<model xmlns="http://www.cellml.org/cellml/2.0#" xmlns:xlink="http://www.w3.org/1999/xlink" name="middle">
  <import xlink:href="deep/decay.cellml">
    <component name="membrane" component_ref="membrane"/>
  </import>
</model>
"""


@pytest.fixture
def site(monkeypatch, data_dir):
    pages = {
        ROOT + "Experiments/main.cellml": MAIN,
        ROOT + "lib/middle.cellml": MIDDLE,
        ROOT + "lib/deep/decay.cellml": (data_dir / "decay.cellml").read_text(encoding="utf-8"),
    }
    requested = []
    real_get_file = cellml.analyser.get_file

    def fake_get_file(file_path, timeout_seconds=15):
        if not str(file_path).startswith("https://"):
            return real_get_file(file_path)
        requested.append(str(file_path))
        try:
            return pages[str(file_path)]
        except KeyError:
            raise urllib.error.URLError(f"not found: {file_path}") from None

    monkeypatch.setattr(cellml.analyser, "get_file", fake_get_file)
    return pages, requested


def test_flatten_resolves_imports_from_a_url(site):
    _, requested = site
    model, issues = parse_model(ROOT + "Experiments/main.cellml")
    assert model is not None, issues
    flat, issues = flatten_model(model, ROOT + "Experiments/")
    assert flat is not None, issues
    assert flat.component("membrane").variable("V") is not None
    # each imported file is downloaded once
    assert sorted(requested[1:]) == [ROOT + "lib/deep/decay.cellml", ROOT + "lib/middle.cellml"]


def test_analyse_from_a_url(site):
    model, _ = parse_model(ROOT + "Experiments/main.cellml")
    analyser_model, issues = analyse_model_full(model, ROOT + "Experiments/")
    assert analyser_model is not None, issues


def test_missing_remote_import_is_reported(site):
    pages, _ = site
    del pages[ROOT + "lib/deep/decay.cellml"]
    model, _ = parse_model(ROOT + "Experiments/main.cellml")
    flat, issues = flatten_model(model, ROOT + "Experiments/")
    assert flat is None
    assert any("lib/deep/decay.cellml" in issue.description for issue in issues.errors)


def test_download_model_keeps_the_layout(site, tmp_path):
    path = download_model(ROOT + "Experiments/main.cellml", tmp_path / "copy")
    assert path == tmp_path / "copy" / "Experiments" / "main.cellml"
    assert (tmp_path / "copy" / "lib" / "middle.cellml").exists()
    assert (tmp_path / "copy" / "lib" / "deep" / "decay.cellml").exists()

    # the local copy works without the web site
    model, _ = parse_model(path)
    analyser_model, issues = analyse_model_full(model, path.parent)
    assert analyser_model is not None, issues

    with pytest.raises(FileExistsError):
        download_model(ROOT + "Experiments/main.cellml", tmp_path / "copy")
    download_model(ROOT + "Experiments/main.cellml", tmp_path / "copy", overwrite=True)


def test_download_model_without_imports(site, tmp_path):
    path = download_model(ROOT + "lib/deep/decay.cellml", tmp_path)
    assert path == tmp_path / "decay.cellml"


def test_download_model_fails_on_a_missing_import(site, tmp_path):
    pages, _ = site
    del pages[ROOT + "lib/middle.cellml"]
    with pytest.raises(OSError):
        download_model(ROOT + "Experiments/main.cellml", tmp_path)


def test_download_model_needs_a_url(tmp_path, decay_path):
    with pytest.raises(ValueError):
        download_model(decay_path, tmp_path)
