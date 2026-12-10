"""
=========
annotator
=========
Helpers around :class:`libcellml.Annotator` to manage element IDs and look
up CellML elements by ID.
"""

from __future__ import annotations

from typing import Any

from libcellml import Annotator, CellmlElementType, Model, Variable

__all__ = [
    "get_annotator",
    "remove_duplicate_ids",
    "assign_all_ids",
    "assign_variable_ids",
    "assign_units_ids",
    "get_element_by_id",
    "get_variable_by_id",
]

# CellmlElementType -> (label returned to the caller, AnyCellmlElement accessor)
_ELEMENT_ACCESSORS: dict[int, tuple[str, str]] = {
    CellmlElementType.MODEL: ("MODEL", "model"),
    CellmlElementType.ENCAPSULATION: ("ENCAPSULATION", "model"),
    CellmlElementType.COMPONENT: ("COMPONENT", "component"),
    CellmlElementType.COMPONENT_REF: ("COMPONENT_REF", "component"),
    CellmlElementType.VARIABLE: ("VARIABLE", "variable"),
    CellmlElementType.RESET: ("RESET", "reset"),
    CellmlElementType.RESET_VALUE: ("RESET_VALUE", "reset"),
    CellmlElementType.TEST_VALUE: ("TEST_VALUE", "reset"),
    CellmlElementType.IMPORT: ("IMPORT", "importSource"),
    CellmlElementType.UNITS: ("UNITS", "units"),
    CellmlElementType.UNIT: ("UNIT", "unitsItem"),
    CellmlElementType.CONNECTION: ("CONNECTION", "variablePair"),
    CellmlElementType.MAP_VARIABLES: ("MAP_VARIABLES", "variablePair"),
}


def get_annotator(model: Model) -> Annotator:
    """Create an :class:`Annotator` for ``model`` with duplicate IDs made unique."""
    annotator = Annotator()
    annotator.setModel(model)
    remove_duplicate_ids(annotator)
    return annotator


def remove_duplicate_ids(annotator: Annotator) -> Annotator:
    """Give a fresh, unique ID to every item that shares an ID with another item."""
    for duplicated_id in annotator.duplicateIds():
        for item in annotator.items(duplicated_id):
            annotator.assignId(item)
    return annotator


def assign_all_ids(annotator: Annotator) -> Annotator:
    """Assign IDs to every element of the model that lacks one."""
    annotator.assignAllIds()
    return annotator


def assign_variable_ids(annotator: Annotator) -> Annotator:
    """Assign IDs to every variable that lacks one."""
    annotator.assignIds(CellmlElementType.VARIABLE)
    return annotator


def assign_units_ids(annotator: Annotator) -> Annotator:
    """Assign IDs to every units element that lacks one."""
    annotator.assignIds(CellmlElementType.UNITS)
    return annotator


def get_element_by_id(annotator: Annotator, element_id: str) -> tuple[str, Any]:
    """Return ``(element_type, element)`` for the element with ``element_id``.

    ``element_type`` is an upper-case label such as ``'VARIABLE'``. For
    connections and map_variables the element is a
    :class:`libcellml.VariablePair`.

    Raises
    ------
    ValueError
        If no single element has that ID, or its type is not supported.
    """
    count = annotator.itemCount(element_id)
    if count == 0:
        raise ValueError(f"No element has the ID '{element_id}'.")
    if count > 1:
        raise ValueError(f"{count} elements share the ID '{element_id}'.")
    item = annotator.item(element_id)
    try:
        label, accessor = _ELEMENT_ACCESSORS[item.type()]
    except KeyError:
        raise ValueError(f"Element type not supported: {item.type()}") from None
    return label, getattr(item, accessor)()


def get_variable_by_id(annotator: Annotator, variable_id: str) -> Variable:
    """Return the variable with ``variable_id``.

    Raises
    ------
    ValueError
        If no variable with that ID is found.
    """
    variable = annotator.variable(variable_id)
    if variable is None:
        raise ValueError(f"Variable not found in annotator: {variable_id}")
    return variable
