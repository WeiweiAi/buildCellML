import json
import re

import pytest

from cellml import ModelGraph, analyse_model, build_model_graph, flatten_model, parse_model
from cellml.analyser import parse_model_string
from cellml.cli import main
from cellml.graph import component_view, equation_view, variable_view


@pytest.fixture
def cell_model(data_dir):
    model, issues = parse_model(data_dir / "cell.cellml")
    assert model is not None, issues
    return model


def _nodes(view):
    return {n.id: n for n in view.nodes}


def _edges(view, kind=None):
    return {(e.source, e.target) for e in view.edges if kind is None or e.kind == kind}


# --- components --------------------------------------------------------------
def test_component_view_nests_by_encapsulation(cell_model):
    nodes = _nodes(component_view(cell_model))
    assert set(nodes) == {"environment", "cell", "membrane", "channel"}
    assert nodes["cell"].parent is None
    assert nodes["membrane"].parent == "cell"
    assert nodes["channel"].parent == "cell"
    assert all(n.kind == "component" for n in nodes.values())
    assert nodes["channel"].data["variables"] == 6


def test_component_view_has_one_edge_per_connected_pair(cell_model):
    view = component_view(cell_model)
    assert _edges(view) == {
        ("cell", "environment"),
        ("cell", "membrane"),
        ("cell", "channel"),
        ("channel", "membrane"),
    }
    by_pair = {(e.source, e.target): e for e in view.edges}
    edge = by_pair[("channel", "membrane")]
    assert edge.kind == "connection"
    assert edge.data["count"] == 2
    assert sorted(edge.data["variables"]) == ["V = V", "i = i"]


def test_component_view_shows_imports(data_dir):
    model, _ = parse_model(data_dir / "importer.cellml")
    (node,) = component_view(model).nodes
    assert node.kind == "import"
    assert node.data["url"] == "decay.cellml"
    assert node.data["reference"] == "membrane"


# --- variables ---------------------------------------------------------------
def test_variable_view(cell_model):
    view = variable_view(cell_model)
    nodes = _nodes(view)
    variables = {i: n for i, n in nodes.items() if n.kind == "variable"}
    assert len(variables) == 12
    assert variables["membrane/V"].parent == "membrane"
    assert variables["membrane/V"].label == "V"
    assert variables["membrane/V"].data["initial_value"] == "1"
    assert variables["membrane/V"].data["units"] == "dimensionless"
    assert variables["membrane/V"].data["interface"] == "public"
    assert nodes["membrane"].kind == "component"
    assert nodes["membrane"].parent == "cell"


def test_variable_view_reports_each_equivalence_once(cell_model):
    view = variable_view(cell_model)
    assert len(view.edges) == 5
    assert _edges(view, "equivalence") == {
        ("cell/t", "environment/t"),
        ("cell/t", "membrane/t"),
        ("cell/t", "channel/t"),
        ("channel/V", "membrane/V"),
        ("channel/i", "membrane/i"),
    }


RESET_MODEL = """<?xml version="1.0" encoding="UTF-8"?>
<model xmlns="http://www.cellml.org/cellml/2.0#" name="resets">
  <component name="c">
    <variable name="x" units="dimensionless"/>
    <variable name="y" units="dimensionless"/>
    <reset variable="x" test_variable="y" order="1">
      <test_value><math xmlns="http://www.w3.org/1998/Math/MathML"/></test_value>
      <reset_value><math xmlns="http://www.w3.org/1998/Math/MathML"/></reset_value>
    </reset>
  </component>
</model>
"""


def test_variable_view_marks_resets():
    model, issues = parse_model_string(RESET_MODEL)
    assert model is not None, issues
    nodes = _nodes(variable_view(model))
    assert nodes["c/x"].data["resets"] == [{"order": 1, "test_variable": "y"}]
    assert "resets" not in nodes["c/y"].data


# --- equations ---------------------------------------------------------------
@pytest.fixture
def cell_equations(cell_model, data_dir):
    flat, issues = flatten_model(cell_model, data_dir)
    assert flat is not None, issues
    analyser_model, issues = analyse_model(flat)
    assert analyser_model is not None, issues
    return equation_view(analyser_model)


def test_equation_view_node_types(cell_equations):
    types = {i: n.data["type"] for i, n in _nodes(cell_equations).items() if n.kind == "variable"}
    assert types == {
        "environment/t": "variable_of_integration",
        "membrane/V": "state",
        "channel/n": "state",
        "membrane/C": "constant",
        "channel/alpha": "constant",
        "channel/g": "constant",
        "channel/i": "algebraic_variable",
    }


def test_equation_view_dependencies(cell_equations):
    # source "is used to compute" target. Connected variables are one node:
    # channel/V is membrane/V, membrane/i is channel/i.
    assert _edges(cell_equations, "dependency") == {
        ("channel/i", "membrane/V"),
        ("membrane/C", "membrane/V"),
        ("channel/alpha", "channel/n"),
        ("channel/n", "channel/n"),
        ("channel/g", "channel/i"),
        ("channel/n", "channel/i"),
        ("membrane/V", "channel/i"),
    }
    nodes = _nodes(cell_equations)
    assert nodes["membrane/V"].data["equation"] == "ode"
    assert nodes["channel/i"].data["equation"] == "algebraic"
    assert nodes["membrane/V"].data["initial_value"] == "1"
    assert "channel/V" in nodes["membrane/V"].data["also_known_as"]


def test_counted_accessors_are_still_needed(cell_model, data_dir):
    # equation_view uses stateCount()/state(i) because, in libcellml 0.7.2,
    # AnalyserEquation.states() returns an object that cannot be iterated.
    # If this starts failing, the workaround can go.
    flat, _ = flatten_model(cell_model, data_dir)
    analyser_model, _ = analyse_model(flat)
    equation = analyser_model.analyserEquations()[0]
    with pytest.raises(TypeError):
        list(equation.states())


# --- whole graph -------------------------------------------------------------
def test_build_model_graph(cell_model, data_dir):
    graph, issues = build_model_graph(cell_model, data_dir)
    assert isinstance(graph, ModelGraph)
    assert not issues.has_errors
    assert list(graph.views) == ["components", "variables", "equations"]
    assert graph.unavailable == {}
    data = json.loads(graph.to_json())
    assert data["name"] == "cell_model"
    assert data["views"]["components"]["nodes"][0] == {
        "id": "environment",
        "label": "environment",
        "kind": "component",
        "parent": None,
        "data": {"variables": 1, "children": 0, "id": "", "has_math": False},
    }


def test_build_model_graph_uses_the_flattened_model_for_variables(data_dir):
    model, _ = parse_model(data_dir / "importer.cellml")
    graph, issues = build_model_graph(model, data_dir)
    assert not issues.has_errors, issues
    assert graph.views["components"].nodes[0].kind == "import"
    assert "membrane/V" in _nodes(graph.views["variables"])
    assert "membrane/V" in _nodes(graph.views["equations"])


def test_build_model_graph_keeps_components_when_flattening_fails(data_dir):
    model, _ = parse_model(data_dir / "broken_import.cellml")
    graph, issues = build_model_graph(model, data_dir)
    assert issues.has_errors
    assert list(graph.views) == ["components"]
    assert set(graph.unavailable) == {"variables", "equations"}
    assert "flatten" in graph.unavailable["variables"]


# --- HTML --------------------------------------------------------------------
def test_html_is_self_contained(cell_model, data_dir):
    graph, _ = build_model_graph(cell_model, data_dir)
    html = graph.to_html()
    assert html.startswith("<!DOCTYPE html>")
    assert "cell_model" in html
    assert not re.search(r"<(script|link|img)[^>]+(src|href)\s*=", html)
    embedded = re.search(
        r'<script type="application/json" id="graph-data">(.*?)</script>', html, re.S
    ).group(1)
    assert json.loads(embedded) == graph.to_dict()


def test_html_survives_hostile_names():
    model, _ = parse_model_string(
        '<model xmlns="http://www.cellml.org/cellml/2.0#" name="&lt;/title&gt;&lt;b&gt;">'
        '<component name="&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;"/></model>'
    )
    graph, _ = build_model_graph(model, ".")
    html = graph.to_html()
    assert "<script>alert(1)" not in html
    assert "</title><b>" not in html
    embedded = re.search(
        r'<script type="application/json" id="graph-data">(.*?)</script>', html, re.S
    ).group(1)
    assert json.loads(embedded)["views"]["components"]["nodes"][0]["label"].startswith("</script>")


def test_repr_html_is_an_iframe(cell_model, data_dir):
    graph, _ = build_model_graph(cell_model, data_dir)
    html = graph._repr_html_()
    assert html.startswith("<iframe") and "srcdoc=" in html
    assert "<script" not in html  # everything is escaped inside srcdoc


def test_write_html_and_cli(data_dir, tmp_path):
    out = tmp_path / "cell.html"
    cell = str(data_dir / "cell.cellml")
    assert main(["graph", cell, str(out)]) == 0
    assert "graph-data" in out.read_text(encoding="utf-8")
    assert main(["graph", cell, str(out)]) == 2  # refuses to overwrite
    assert main(["graph", cell, str(out), "-f"]) == 0


def test_cli_graph_reports_partial_graph(data_dir, tmp_path, capsys):
    out = tmp_path / "broken.html"
    assert main(["graph", str(data_dir / "broken_import.cellml"), str(out)]) == 1
    assert out.exists()
    assert "variables" in capsys.readouterr().err
