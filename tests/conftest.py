from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data"


@pytest.fixture
def data_dir() -> Path:
    return DATA


@pytest.fixture
def decay_path() -> Path:
    return DATA / "decay.cellml"


@pytest.fixture
def decay_model(decay_path):
    from cellml import parse_model

    model, issues = parse_model(decay_path)
    assert model is not None, issues
    return model
