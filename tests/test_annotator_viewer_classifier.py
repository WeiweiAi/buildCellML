import json

import pytest

from cellml import (
    Domain,
    PhysicalRole,
    SemanticUnitClassifier,
    SemanticVariableClassifier,
    analyse_model_full,
)
from cellml.annotator import (
    assign_all_ids,
    get_annotator,
    get_element_by_id,
    get_variable_by_id,
)
from cellml.issues import CellMLIssue, IssueLog, Level
from cellml.viewer import format_component_tree, group_variables, list_equivalent_variables


# --- annotator ---------------------------------------------------------------
def test_get_element_by_id(decay_model):
    # Regression: type names used to be compared in upper case while libcellml
    # returns lower case, so every lookup raised ValueError.
    annotator = assign_all_ids(get_annotator(decay_model))
    variable = decay_model.component("membrane").variable("V")
    kind, element = get_element_by_id(annotator, variable.id())
    assert kind == "VARIABLE"
    assert element.name() == "V"

    kind, element = get_element_by_id(annotator, decay_model.id())
    assert kind == "MODEL"

    assert get_variable_by_id(annotator, variable.id()).name() == "V"


def test_get_element_by_id_missing(decay_model):
    annotator = get_annotator(decay_model)
    with pytest.raises(ValueError, match="No element has the ID 'nope'"):
        get_element_by_id(annotator, "nope")
    with pytest.raises(ValueError):
        get_variable_by_id(annotator, "nope")


# --- viewer ------------------------------------------------------------------
def test_equivalent_variables(decay_model):
    v = decay_model.component("membrane").variable("V")
    records = list_equivalent_variables(v)
    assert records[0][:2] == ["V", "membrane"]
    assert ["V_obs", "observer"] == records[1][:2]


def test_group_variables(decay_model):
    # Regression: groups used to compare Variable objects against string
    # lists, so connected variables were never merged.
    groups = group_variables(decay_model)
    names = sorted(sorted(r[0] for r in g) for g in groups)
    assert names == [["V", "V_obs"], ["k"], ["t"]]


def test_component_tree(decay_model):
    tree = format_component_tree(decay_model)
    assert "Model 'decay' has 2 components" in tree
    assert "Component 'membrane'" in tree


# --- issues ------------------------------------------------------------------
def test_issue_log_rendering():
    log = IssueLog()
    assert str(log) == "No issues found."
    log.add(CellMLIssue("x", Level.WARNING, "careful <b>"))
    assert not log.has_errors
    log.error("y", "boom")
    assert log.has_errors
    assert "&lt;b&gt;" in log.to_html()
    assert len(log + IssueLog()) == 2


# --- classifier --------------------------------------------------------------
@pytest.fixture
def unit_classifier(data_dir):
    return SemanticUnitClassifier(
        data_dir / "baseline_units.ttl", data_dir / "baseline_units.cellml"
    )


def test_unit_classifier_ignores_unknown_opb(unit_classifier):
    # per_second maps to an OPB id that is not in the ontology, so it is skipped.
    assert [s.unit_name for s in unit_classifier.signatures] == ["volt_units"]


def test_classify_variables(unit_classifier, decay_model, data_dir, tmp_path):
    analyser_model, issues = analyse_model_full(decay_model, data_dir)
    assert analyser_model is not None, issues

    sigs = SemanticVariableClassifier(unit_classifier, analyser_model).classify_variables()
    by_name = {s.variable_name: s for s in sigs}
    assert by_name["V"].domain == Domain.ELECTRICAL.name
    assert by_name["V"].role == PhysicalRole.EFFORT.name
    assert by_name["V"].opb_id == "OPB_00506"
    assert by_name["k"].role == PhysicalRole.UNCLASSIFIED.name

    out = SemanticVariableClassifier.save_variable_signatures_to_json(sigs, tmp_path / "s.json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert {"variable_name", "equivalentVariables"} <= set(data[0])


def test_unit_classifier_infers_baseline_from_ttl(data_dir):
    clf = SemanticUnitClassifier(data_dir / "baseline_units.ttl")
    assert [s.unit_name for s in clf.signatures] == ["volt_units"]
    assert str(clf.baseline_cellml_path).endswith("baseline_units.cellml")


@pytest.mark.network
def test_unit_classifier_default_remote_ttl():
    from cellml.classifier import DEFAULT_TTL_URL

    clf = SemanticUnitClassifier(DEFAULT_TTL_URL)
    assert str(clf.baseline_cellml_path).startswith("https://")
    assert len(clf.signatures) > 10


def test_unit_classifier_bad_files(tmp_path, data_dir):
    with pytest.raises(ValueError):
        SemanticUnitClassifier(tmp_path / "missing.ttl", data_dir / "baseline_units.cellml")
    with pytest.raises(ValueError):
        SemanticUnitClassifier(data_dir / "baseline_units.ttl", tmp_path / "missing.cellml")


def test_classify_variables_includes_variable_of_integration(
    unit_classifier, decay_model, data_dir
):
    analyser_model, issues = analyse_model_full(decay_model, data_dir)
    assert analyser_model is not None, issues
    sigs = SemanticVariableClassifier(unit_classifier, analyser_model).classify_variables()
    by_name = {s.variable_name: s for s in sigs}
    assert by_name["t"].variable_type == "variable_of_integration"


def test_view_components(decay_model, capsys):
    from cellml.viewer import view_components

    components = view_components(decay_model)
    assert [c.name() for c in components] == ["membrane", "observer"]
    assert "Component 'observer'" in capsys.readouterr().out

    view_components(decay_model, print_details=False)
    assert "Component" not in capsys.readouterr().out


def test_no_camel_case_aliases():
    import cellml.annotator
    import cellml.coder
    import cellml.viewer

    for module, name in [
        (cellml.annotator, "getAnnotator"),
        (cellml.coder, "writeCellML"),
        (cellml.coder, "toCellML2"),
        (cellml.viewer, "view_equivalent_variables"),
    ]:
        assert not hasattr(module, name)
    assert not hasattr(SemanticVariableClassifier, "analyserModel")
