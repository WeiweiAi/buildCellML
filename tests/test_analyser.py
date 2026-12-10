import pytest

from cellml import (
    IssueLog,
    analyse_model,
    analyse_model_full,
    flatten_model,
    get_mtype,
    parse_model,
    parse_model_string,
    resolve_imports,
    validate_model,
)
from cellml.analyser import find_external_variables


def test_parse_valid_model(decay_path):
    model, issues = parse_model(decay_path, strict_mode=True)
    assert model is not None
    assert model.name() == "decay"
    assert isinstance(issues, IssueLog)
    assert not issues.has_errors


def test_parse_missing_file_reports_error(tmp_path):
    model, issues = parse_model(tmp_path / "nope.cellml")
    assert model is None
    assert issues.has_errors
    assert "Unable to read" in issues.errors[0].description


def test_parse_invalid_xml_reports_error():
    model, issues = parse_model_string("<model", strict_mode=True)
    assert model is None
    assert issues.has_errors


def test_parse_cellml1_non_strict_is_message_not_error(data_dir):
    model, issues = parse_model(data_dir / "decay_v1.cellml", strict_mode=False)
    assert model is not None
    assert issues  # informational message about CellML 1.0
    assert not issues.has_errors


def test_validate(decay_model):
    is_valid, issues = validate_model(decay_model)
    assert is_valid
    assert not issues.has_errors


def test_resolve_and_flatten_imports(data_dir):
    model, _ = parse_model(data_dir / "importer.cellml")
    importer, issues = resolve_imports(model, data_dir)
    assert importer is not None, issues

    flat, issues = flatten_model(model, data_dir)
    assert flat is not None, issues
    assert not flat.hasImports()
    assert flat.component("membrane") is not None


def test_unresolved_import_is_error(data_dir):
    model, _ = parse_model(data_dir / "broken_import.cellml")
    importer, issues = resolve_imports(model, data_dir)
    assert importer is None
    assert issues.has_errors
    flat, _ = flatten_model(model, data_dir)
    assert flat is None


def test_resolve_imports_rejects_bad_base_dir(decay_model):
    with pytest.raises(TypeError):
        resolve_imports(decay_model, 42)


def test_analyse_full_flattens_imports(data_dir):
    # Regression: the model used to be analysed without flattening, which
    # silently produced an 'unknown' model for anything with imports.
    model, _ = parse_model(data_dir / "importer.cellml")
    analyser_model, issues = analyse_model_full(model, data_dir)
    assert analyser_model is not None, issues
    assert get_mtype(analyser_model) == "ode"


def test_analyse_model_rejects_unflattened(data_dir):
    model, _ = parse_model(data_dir / "importer.cellml")
    analyser_model, issues = analyse_model(model)
    assert analyser_model is None
    assert issues.has_errors


def test_external_variables(decay_model, data_dir):
    info = {"ext": {"component": "membrane", "name": "k"}}
    analyser_model, issues = analyse_model_full(decay_model, data_dir, info)
    assert analyser_model is not None, issues
    assert analyser_model.externalVariableCount() == 1


def test_external_variables_accepts_list(decay_model):
    found = find_external_variables(decay_model, [{"component": "membrane", "name": "k"}])
    assert [v.name() for v in found] == ["k"]


@pytest.mark.parametrize(
    "info",
    [
        {"x": {"component": "missing", "name": "k"}},
        {"x": {"component": "membrane", "name": "missing"}},
        {"x": {"name": "k"}},
    ],
)
def test_bad_external_variables_reported(decay_model, data_dir, info):
    analyser_model, issues = analyse_model_full(decay_model, data_dir, info)
    assert analyser_model is None
    assert issues.has_errors
