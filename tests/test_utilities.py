import io
import os
from email.message import Message

import cellml
from cellml.utilities import base_dir_of, get_file


def test_base_dir_of_local_path(tmp_path):
    base = base_dir_of(tmp_path / "model.cellml")
    assert base == str(tmp_path.resolve()) + os.sep


def test_base_dir_of_url():
    assert base_dir_of("https://example.org/models/a/model.cellml") == "https://example.org/models/a/"


class _Response(io.BytesIO):
    def __init__(self, body: bytes, charset: str):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = f"text/xml; charset={charset}"


def test_get_file_falls_back_to_utf8_for_unknown_charset(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen", lambda *a, **k: _Response("naïve".encode(), "bogus")
    )
    assert get_file("https://example.org/model.cellml") == "naïve"


def test_find_external_variables_is_exported():
    assert cellml.find_external_variables is cellml.analyser.find_external_variables
