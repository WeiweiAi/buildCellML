"""
=====
graph
=====
A graph view of the structure of a CellML model.

:func:`build_model_graph` describes a model as up to three views, each a set
of nodes and edges:

``components``
    Components nested by encapsulation, with one edge between every pair of
    components that share connected variables. Built from the model as
    written, so imported components show up as imports.
``variables``
    Variables inside their components, with one edge per variable
    equivalence. Built from the flattened model, so imported content is
    included.
``equations``
    Which variable is used to compute which, taken from the analysed
    equations. Connected variables are a single node here.

The result is plain data (:meth:`ModelGraph.to_dict`) and can be written as
one self-contained, interactive HTML page (:meth:`ModelGraph.write_html`)
that also displays inline in Jupyter.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from libcellml import AnalyserEquation, AnalyserEquationAst, AnalyserModel, Component, Model, Variable

from .analyser import (
    ExternalVariableInfo,
    analyse_model,
    analyser_variables,
    find_external_variables,
    flatten_model,
)
from .issues import IssueLog
from .utilities import PathLike, write_text
from .viewer import all_components, list_equivalent_variables, variable_key

__all__ = [
    "GraphNode",
    "GraphEdge",
    "GraphView",
    "ModelGraph",
    "component_view",
    "variable_view",
    "equation_view",
    "build_model_graph",
]


@dataclass(frozen=True)
class GraphNode:
    """A component, an imported component or a variable.

    ``parent`` is the id of the component box the node sits in, if any.
    """

    id: str
    label: str
    kind: str  # "component" | "import" | "variable"
    parent: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphEdge:
    """A link between two nodes.

    ``connection`` and ``equivalence`` edges have no direction. A
    ``dependency`` edge reads "source is used to compute target".
    """

    source: str
    target: str
    kind: str  # "connection" | "equivalence" | "dependency"
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphView:
    nodes: list[GraphNode]
    edges: list[GraphEdge]


@dataclass
class ModelGraph:
    """The views of one model.

    Attributes
    ----------
    name:
        The model's name.
    views:
        ``{"components" | "variables" | "equations": GraphView}``. A view is
        missing when it could not be built.
    unavailable:
        ``{view name: reason}`` for every missing view.
    """

    name: str
    views: dict[str, GraphView]
    unavailable: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return the graph as plain dicts and lists (JSON-serialisable)."""
        return asdict(self)

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def to_html(self) -> str:
        """Return a self-contained interactive HTML page showing the graph.

        The page needs no network access: the drawing library is included.
        """
        # "<", ">" and "&" are escaped so that no name in the model can close
        # the <script> element the JSON is embedded in.
        payload = self.to_json().translate({ord("<"): "\\u003c", ord(">"): "\\u003e", ord("&"): "\\u0026"})
        parts = {
            "TITLE": html.escape(self.name),
            "GRAPH_JSON": payload,
            "CYTOSCAPE_JS": _asset("cytoscape.min.js"),
        }
        return re.sub(r"%%([A-Z_]+)%%", lambda m: parts[m.group(1)], _asset("graph_template.html"))

    def write_html(self, file_path: PathLike, overwrite: bool = False) -> Path:
        """Write :meth:`to_html` to ``file_path`` and return the path.

        Raises
        ------
        FileExistsError
            If ``file_path`` exists and ``overwrite`` is ``False``.
        """
        return write_text(file_path, self.to_html(), overwrite=overwrite)

    def _repr_html_(self) -> str:
        # An iframe keeps the page's styles and scripts apart from the notebook's.
        return (
            f'<iframe srcdoc="{html.escape(self.to_html(), quote=True)}" '
            'style="width:100%;height:600px;border:1px solid #ccc" '
            'title="CellML model graph"></iframe>'
        )


@cache
def _asset(name: str) -> str:
    return resources.files("cellml").joinpath("assets", name).read_text(encoding="utf-8")


def _variable_id(variable: Variable) -> str:
    return "/".join(variable_key(variable))


def _parent_id(component: Component) -> str | None:
    parent = component.parent()
    return parent.name() if isinstance(parent, Component) else None


def _component_node(component: Component) -> GraphNode:
    data: dict[str, Any] = {
        "variables": component.variableCount(),
        "children": component.componentCount(),
        "id": component.id(),
        "has_math": bool(component.math().strip()),
    }
    if component.isImport():
        data["url"] = component.importSource().url()
        data["reference"] = component.importReference()
    return GraphNode(
        id=component.name(),
        label=component.name(),
        kind="import" if component.isImport() else "component",
        parent=_parent_id(component),
        data=data,
    )


def _equivalences(model: Model) -> list[tuple[Variable, Variable]]:
    """Every pair of directly connected variables, each pair once."""
    seen: set[tuple[str, str]] = set()
    pairs: list[tuple[Variable, Variable]] = []
    for component in all_components(model):
        for i in range(component.variableCount()):
            variable = component.variable(i)
            for j in range(variable.equivalentVariableCount()):
                first, second = sorted(
                    (variable, variable.equivalentVariable(j)), key=_variable_id
                )
                key = (_variable_id(first), _variable_id(second))
                if key not in seen:
                    seen.add(key)
                    pairs.append((first, second))
    return pairs


def component_view(model: Model) -> GraphView:
    """Components nested by encapsulation, linked where their variables are connected.

    Works on any parsed model. Imported components are nodes of kind
    ``"import"`` that carry the import ``url`` and ``reference``.
    """
    nodes = [_component_node(component) for component in all_components(model)]

    connections: dict[tuple[str, str], list[str]] = {}
    for first, second in _equivalences(model):
        pair = (variable_key(first)[0], variable_key(second)[0])
        connections.setdefault(pair, []).append(f"{first.name()} = {second.name()}")
    edges = [
        GraphEdge(source, target, "connection", {"count": len(names), "variables": names})
        for (source, target), names in connections.items()
    ]
    return GraphView(nodes, edges)


def _resets(component: Component) -> dict[str, list[dict[str, Any]]]:
    resets: dict[str, list[dict[str, Any]]] = {}
    for i in range(component.resetCount()):
        reset = component.reset(i)
        variable, test_variable = reset.variable(), reset.testVariable()
        if variable is None:
            continue
        resets.setdefault(variable.name(), []).append(
            {
                "order": reset.order(),
                "test_variable": test_variable.name() if test_variable is not None else "",
            }
        )
    return resets


def variable_view(model: Model) -> GraphView:
    """Variables inside their components, with one edge per variable equivalence.

    Pass a flattened model to include imported content: in a model with
    imports, imported components have no variables of their own.
    """
    nodes: list[GraphNode] = []
    for component in all_components(model):
        nodes.append(_component_node(component))
        resets = _resets(component)
        for i in range(component.variableCount()):
            variable = component.variable(i)
            units = variable.units()
            data: dict[str, Any] = {
                "units": units.name() if units is not None else "",
                "initial_value": variable.initialValue(),
                "interface": variable.interfaceType(),
                "id": variable.id(),
            }
            if variable.name() in resets:
                data["resets"] = resets[variable.name()]
            nodes.append(
                GraphNode(
                    id=_variable_id(variable),
                    label=variable.name(),
                    kind="variable",
                    parent=component.name(),
                    data=data,
                )
            )
    edges = [
        GraphEdge(_variable_id(first), _variable_id(second), "equivalence")
        for first, second in _equivalences(model)
    ]
    return GraphView(nodes, edges)


def _computed_by(equation: AnalyserEquation) -> list:
    """The analyser variables an equation computes.

    libcellml 0.7.2: ``equation.states()`` and friends return an object that
    cannot be iterated from Python, so the counted accessors are used.
    """
    accessors = (
        (equation.stateCount, equation.state),
        (equation.computedConstantCount, equation.computedConstant),
        (equation.algebraicVariableCount, equation.algebraicVariable),
        (equation.externalVariableCount, equation.externalVariable),
    )
    return [get(i) for count, get in accessors for i in range(count())]


def _mentioned_in(ast: AnalyserEquationAst | None) -> list[Variable]:
    """The variables an equation mentions, outside of derivatives.

    ``d(V)/d(t)`` names the rate being computed, not values the equation
    reads, so ``diff`` subtrees are skipped.
    """
    variables: list[Variable] = []
    stack = [ast]
    while stack:  # iterative: equations can be deeply nested
        node = stack.pop()
        if node is None or node.type() == AnalyserEquationAst.Type.DIFF:
            continue
        if node.variable() is not None:
            variables.append(node.variable())
        stack.extend((node.rightChild(), node.leftChild()))
    return variables


def equation_view(analyser_model: AnalyserModel) -> GraphView:
    """Which variable is used to compute which.

    There is one node per analysed variable, so a set of connected variables
    appears once, under the variable libcellml treats as its representative;
    the others are listed in the node's ``also_known_as``. An edge from A to
    B means A appears in the equation that computes B. For a state, that is
    the equation for its rate, so a state whose rate depends on its own value
    has an edge to itself.
    """
    variables = analyser_variables(analyser_model)

    computed_by: dict[str, AnalyserEquation] = {}
    edges: dict[tuple[str, str], GraphEdge] = {}
    for equation in analyser_model.analyserEquations():
        equation_type = AnalyserEquation.typeAsString(equation.type())
        targets = [_variable_id(v.variable()) for v in _computed_by(equation)]
        for target in targets:
            computed_by.setdefault(target, equation)
        is_rate = equation.type() == AnalyserEquation.Type.ODE
        for mentioned in _mentioned_in(equation.ast()):
            representative = analyser_model.analyserVariable(mentioned)
            if representative is None:
                continue
            source = _variable_id(representative.variable())
            for target in targets:
                if source == target and not is_rate:
                    continue  # "i = g*n*V" mentions i, but does not read it
                edges.setdefault(
                    (source, target),
                    GraphEdge(source, target, "dependency", {"equation": equation_type}),
                )

    boxes: dict[str, GraphNode] = {}
    nodes: list[GraphNode] = []
    for analyser_variable in variables:
        variable = analyser_variable.variable()
        component = variable.parent()
        while isinstance(component, Component) and component.name() not in boxes:
            boxes[component.name()] = _component_node(component)
            component = component.parent()

        units = variable.units()
        initialising = analyser_variable.initialisingVariable()
        node_id = _variable_id(variable)
        equation = computed_by.get(node_id)
        nodes.append(
            GraphNode(
                id=node_id,
                label=variable.name(),
                kind="variable",
                parent=variable_key(variable)[0] or None,
                data={
                    "type": analyser_variable.typeAsString(analyser_variable.type()),
                    "units": units.name() if units is not None else "",
                    "initial_value": initialising.initialValue() if initialising is not None else "",
                    "equation": AnalyserEquation.typeAsString(equation.type()) if equation else "",
                    "id": variable.id(),
                    "also_known_as": [
                        f"{component_name}/{name}"
                        for name, component_name, *_ in list_equivalent_variables(variable)[1:]
                    ],
                },
            )
        )
    return GraphView([*boxes.values(), *nodes], list(edges.values()))


def _first_error(issues: IssueLog) -> str:
    return issues.errors[-1].description if issues.errors else "unknown error"


def build_model_graph(
    model: Model,
    base_dir: PathLike,
    external_variables_info: Mapping[Any, ExternalVariableInfo]
    | Iterable[ExternalVariableInfo]
    | None = None,
    strict_mode: bool = True,
) -> tuple[ModelGraph, IssueLog]:
    """Build the graph view of ``model``.

    A graph is always returned. The ``components`` view comes from the model
    as written. The ``variables`` view needs the model to flatten, and the
    ``equations`` view needs it to analyse as well; a view that cannot be
    built is left out, with the reason in :attr:`ModelGraph.unavailable` and
    the details in the returned :class:`IssueLog`.

    Parameters
    ----------
    model:
        The CellML model (may contain imports).
    base_dir:
        Directory that import URLs are relative to.
    external_variables_info:
        External variables, as for :func:`cellml.analyser.analyse_model_full`.
    strict_mode:
        Whether imported models must be CellML 2.0.
    """
    # Before flattening: resolving imports attaches the imported models.
    graph = ModelGraph(model.name(), {"components": component_view(model)})

    flat_model, issues = flatten_model(model, base_dir, strict_mode)
    if flat_model is None:
        reason = f"the model could not be flattened ({_first_error(issues)})"
        graph.unavailable = {"variables": reason, "equations": reason}
        return graph, issues
    graph.views["variables"] = variable_view(flat_model)

    try:
        external_variables = find_external_variables(flat_model, external_variables_info or {})
    except ValueError as err:
        issues.error("build_model_graph", str(err))
        graph.unavailable["equations"] = str(err)
        return graph, issues

    analyser_model, analyse_issues = analyse_model(flat_model, external_variables)
    issues += analyse_issues
    if analyser_model is None:
        # The first error says what is wrong; the last only says analysis failed.
        graph.unavailable["equations"] = analyse_issues.errors[0].description
        return graph, issues
    graph.views["equations"] = equation_view(analyser_model)
    return graph, issues
