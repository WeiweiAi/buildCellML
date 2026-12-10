"""
======
viewer
======
Inspect the structure of CellML models: component hierarchies and sets of
equivalent (connected) variables.

``view_components`` prints to stdout for interactive use; the
``format_``/``list_``/``group_`` functions return data and print nothing.
For a picture of the model, see :mod:`cellml.graph`.
"""

from __future__ import annotations

from libcellml import Component, Model, Variable

__all__ = [
    "format_component_tree",
    "view_components",
    "variable_record",
    "list_equivalent_variables",
    "group_variables",
    "variable_key",
    "all_components",
    "all_variables",
]

VariableRecord = list  # [name, component name, units name, initial value]


def _component_lines(component: Component, depth: int) -> list[str]:
    indent = "    " * depth + "  - "
    lines = [
        f"{indent}Component '{component.name()}' has {component.componentCount()} child components"
    ]
    for i in range(component.componentCount()):
        lines.extend(_component_lines(component.component(i), depth + 1))
    return lines


def format_component_tree(model: Model) -> str:
    """Return a printable tree of the model's component hierarchy."""
    lines = [f"Model '{model.name()}' has {model.componentCount()} components"]
    for i in range(model.componentCount()):
        lines.extend(_component_lines(model.component(i), 0))
    return "\n".join(lines)


def view_components(model: Model, print_details: bool = True) -> list[Component]:
    """Print the component hierarchy of ``model`` and return its top-level components."""
    if print_details:
        print(format_component_tree(model))
    else:
        print(f"Model '{model.name()}' has {model.componentCount()} components")
    return [model.component(i) for i in range(model.componentCount())]


def variable_record(variable: Variable) -> VariableRecord:
    """Describe a variable as ``[name, component, units, initial_value]``."""
    parent = variable.parent()
    units = variable.units()
    return [
        variable.name(),
        parent.name() if parent is not None else "",
        units.name() if units is not None else "",
        variable.initialValue(),
    ]


def variable_key(variable: Variable) -> tuple[str, str]:
    """Identify a variable within one model as ``(component name, variable name)``."""
    parent = variable.parent()
    return (parent.name() if parent is not None else "", variable.name())


def _walk_equivalent(variable: Variable) -> list[Variable]:
    """Return ``variable`` and every variable transitively equivalent to it."""
    seen = {variable_key(variable)}
    ordered = [variable]
    stack = [variable]
    while stack:  # iterative to avoid recursion limits on large models
        current = stack.pop()
        for i in range(current.equivalentVariableCount()):
            other = current.equivalentVariable(i)
            key = variable_key(other)
            if key not in seen:
                seen.add(key)
                ordered.append(other)
                stack.append(other)
    return ordered


def list_equivalent_variables(variable: Variable) -> list[VariableRecord]:
    """Return records for ``variable`` and all variables equivalent to it.

    The first record always describes ``variable`` itself.
    """
    if variable is None:
        raise ValueError("variable must not be None")
    return [variable_record(v) for v in _walk_equivalent(variable)]


def all_components(component_parent: Model | Component) -> list[Component]:
    """Return every component below ``component_parent``, parents before their children."""
    components: list[Component] = []
    for i in range(component_parent.componentCount()):
        component = component_parent.component(i)
        components.append(component)
        components.extend(all_components(component))
    return components


def all_variables(component_parent: Model | Component) -> list[Variable]:
    """Return the variables of every component below ``component_parent``."""
    return [
        component.variable(i)
        for component in all_components(component_parent)
        for i in range(component.variableCount())
    ]


def group_variables(model: Model) -> list[list[VariableRecord]]:
    """Group all variables of ``model`` (including encapsulated components) by equivalence.

    Each group is a list of records as returned by :func:`variable_record`.
    """
    seen: set[tuple[str, str]] = set()
    groups: list[list[VariableRecord]] = []
    for variable in all_variables(model):
        if variable_key(variable) in seen:
            continue
        members = _walk_equivalent(variable)
        seen.update(variable_key(v) for v in members)
        groups.append([variable_record(v) for v in members])
    return groups
