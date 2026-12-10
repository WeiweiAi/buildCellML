"""
========
analyser
========
Parse, validate, resolve imports, flatten and analyse CellML models.

Every pipeline function returns ``(result, issues)`` where ``issues`` is an
:class:`~cellml.issues.IssueLog`. ``result`` is ``None`` when the step failed
(i.e. ``issues.has_errors`` is true). Warnings and messages never cause a
step to fail.

Functions
---------
* parse_model(filename, strict_mode=False)
* parse_model_string(content, strict_mode=False)
* validate_model(model)
* resolve_imports(model, base_dir, strict_mode=True)
* flatten_model(model, base_dir, strict_mode=True)
* analyse_model(flat_model, external_variables=None)
* analyse_model_full(model, base_dir, external_variables_info=None, strict_mode=True)
* analyser_variables(analyser_model)
* get_mtype(analyser_model)
* find_external_variables(flat_model, external_variables_info)
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from typing import Any

from libcellml import (
    Analyser,
    AnalyserExternalVariable,
    AnalyserModel,
    AnalyserVariable,
    Importer,
    Model,
    Parser,
    Validator,
    Variable,
)

from .issues import IssueLog, collect_issues
from .utilities import PathLike, get_file

__all__ = [
    "parse_model",
    "parse_model_string",
    "validate_model",
    "resolve_imports",
    "flatten_model",
    "analyse_model",
    "analyse_model_full",
    "analyser_variables",
    "get_mtype",
    "find_external_variables",
]

ExternalVariableInfo = Mapping[str, str]
"""``{'component': <component name>, 'name': <variable name>}``"""


def parse_model_string(content: str, strict_mode: bool = False) -> tuple[Model | None, IssueLog]:
    """Parse CellML text into a :class:`libcellml.Model`.

    Parameters
    ----------
    content:
        The serialised CellML document.
    strict_mode:
        If ``False`` (default) CellML 1.0/1.1 documents are accepted and
        converted to CellML 2.0 in memory.
    """
    parser = Parser(strict_mode)
    model = parser.parseModel(content)
    issues = collect_issues("parse_model", parser)
    if issues.has_errors:
        return None, issues
    return model, issues


def parse_model(filename: PathLike, strict_mode: bool = False) -> tuple[Model | None, IssueLog]:
    """Parse a CellML file (local path or HTTP(S) URL) into a :class:`libcellml.Model`.

    Read errors (missing file, network failure, ...) are reported as an error
    in the returned :class:`IssueLog` rather than raised.
    """
    try:
        content = get_file(filename)
    except (OSError, ValueError, UnicodeDecodeError) as err:
        issues = IssueLog()
        issues.error("parse_model", f"Unable to read '{filename}': {err}")
        return None, issues
    return parse_model_string(content, strict_mode)


def validate_model(model: Model) -> tuple[bool, IssueLog]:
    """Validate a CellML model. Returns ``(is_valid, issues)``."""
    validator = Validator()
    validator.validateModel(model)
    issues = collect_issues("validate_model", validator)
    return not issues.has_errors, issues


def resolve_imports(
    model: Model, base_dir: PathLike, strict_mode: bool = True
) -> tuple[Importer | None, IssueLog]:
    """Resolve the imports of ``model`` relative to ``base_dir``.

    Parameters
    ----------
    base_dir:
        Directory (or URL prefix) that relative import URLs are resolved
        against. Use :func:`cellml.utilities.base_dir_of` to derive it from
        a model file path.

    Returns
    -------
    (Importer | None, IssueLog)
        The importer, or ``None`` if errors occurred or imports remain
        unresolved.
    """
    if not isinstance(base_dir, (str, os.PathLike)):
        raise TypeError(f"base_dir must be a str or path-like object, not {type(base_dir).__name__}")

    importer = Importer(strict_mode)
    importer.resolveImports(model, os.fspath(base_dir))
    issues = collect_issues("resolve_imports", importer)
    if model.hasUnresolvedImports():
        issues.error("resolve_imports", "The model has unresolved imports.")
        for requirement in model.importRequirements():
            issues.error("resolve_imports", f"Import requirement: {requirement}")
    if issues.has_errors:
        return None, issues
    return importer, issues


def flatten_model(
    model: Model, base_dir: PathLike, strict_mode: bool = True
) -> tuple[Model | None, IssueLog]:
    """Resolve imports, validate and flatten ``model``.

    The input model is not modified; a new flattened model is returned.
    """
    importer, issues = resolve_imports(model, base_dir, strict_mode)
    if importer is None:
        return None, issues

    is_valid, validate_issues = validate_model(model)
    issues += validate_issues
    if not is_valid:
        issues.error("flatten_model", "The model is not valid.")
        return None, issues

    flat_model = importer.flattenModel(model)
    issues += collect_issues("flatten_model", importer)
    if flat_model is None:
        issues.error("flatten_model", "Unable to flatten the model.")
        return None, issues
    return flat_model, issues


def analyse_model(
    flat_model: Model,
    external_variables: Mapping[Variable, Iterable[Variable]] | None = None,
) -> tuple[AnalyserModel | None, IssueLog]:
    """Analyse a flattened CellML model.

    Parameters
    ----------
    flat_model:
        A flattened model (no imports).
    external_variables:
        ``{external_variable: [dependency, ...]}`` where all keys and values
        are :class:`libcellml.Variable` objects of ``flat_model``.
    """
    issues = IssueLog()
    if flat_model.hasImports():
        issues.error("analyse_model", "The model has imports; flatten it before analysing.")
        return None, issues

    analyser = Analyser()
    for variable, dependencies in (external_variables or {}).items():
        aev = AnalyserExternalVariable(variable)
        for dependency in dependencies:
            aev.addDependency(dependency)
        if not analyser.addExternalVariable(aev):
            issues.error(
                "analyse_model",
                f"Unable to add external variable '{variable.name()}' to the analyser.",
            )
            return None, issues

    analyser.analyseModel(flat_model)
    issues += collect_issues("analyse_model", analyser)
    analyser_model = analyser.analyserModel()
    if issues.has_errors or analyser_model is None or not analyser_model.isValid():
        mtype = get_mtype(analyser_model) if analyser_model is not None else "unknown"
        issues.error("analyse_model", f"Unable to analyse the model (model type: {mtype}).")
        return None, issues
    return analyser_model, issues


def find_external_variables(
    flat_model: Model,
    external_variables_info: Mapping[Any, ExternalVariableInfo] | Iterable[ExternalVariableInfo],
) -> dict[Variable, list[Variable]]:
    """Look up external variables in ``flat_model``.

    Parameters
    ----------
    external_variables_info:
        Either ``{id: {'component': ..., 'name': ...}}`` or an iterable of
        ``{'component': ..., 'name': ...}`` mappings.

    Returns
    -------
    dict
        ``{variable: []}`` (no dependencies), suitable for :func:`analyse_model`.

    Raises
    ------
    ValueError
        If a component or variable cannot be found, or an entry is malformed.
    """
    entries = (
        external_variables_info.values()
        if isinstance(external_variables_info, Mapping)
        else external_variables_info
    )
    result: dict[Variable, list[Variable]] = {}
    for info in entries:
        try:
            component_name, variable_name = info["component"], info["name"]
        except (KeyError, TypeError) as err:
            raise ValueError(
                f"External variable info must have 'component' and 'name' keys, got {info!r}"
            ) from err
        # TODO: consider equivalent variables in other components.
        component = flat_model.component(component_name, True)
        variable = component.variable(variable_name) if component is not None else None
        if variable is None:
            raise ValueError(
                f"External variable '{variable_name}' in component '{component_name}' "
                "was not found in the flattened model."
            )
        result[variable] = []
    return result


def analyse_model_full(
    model: Model,
    base_dir: PathLike,
    external_variables_info: Mapping[Any, ExternalVariableInfo]
    | Iterable[ExternalVariableInfo]
    | None = None,
    strict_mode: bool = True,
) -> tuple[AnalyserModel | None, IssueLog]:
    """Resolve imports, validate, flatten and analyse ``model``.

    Parameters
    ----------
    model:
        The CellML model (may contain imports).
    base_dir:
        Directory that import URLs are relative to.
    external_variables_info:
        External variables, as ``{id: {'component': ..., 'name': ...}}``.
        Components and names refer to the *flattened* model.
    strict_mode:
        Whether imported models must be CellML 2.0.
    """
    flat_model, issues = flatten_model(model, base_dir, strict_mode)
    if flat_model is None:
        return None, issues

    try:
        external_variables = find_external_variables(flat_model, external_variables_info or {})
    except ValueError as err:
        issues.error("analyse_model_full", str(err))
        return None, issues

    analyser_model, analyse_issues = analyse_model(flat_model, external_variables)
    return analyser_model, issues + analyse_issues


def analyser_variables(analyser_model: AnalyserModel) -> list[AnalyserVariable]:
    """Return every variable of an analysed model.

    The variable of integration comes first (if the model has one), then
    states, constants, computed constants, algebraic and external variables.
    """
    voi = analyser_model.voi()
    return [
        *([voi] if voi is not None else []),
        *analyser_model.states(),
        *analyser_model.constants(),
        *analyser_model.computedConstants(),
        *analyser_model.algebraicVariables(),
        *analyser_model.externalVariables(),
    ]


def get_mtype(analyser_model: AnalyserModel) -> str:
    """Return the model type as a string.

    One of ``'unknown'``, ``'algebraic'``, ``'dae'``, ``'invalid'``, ``'nla'``,
    ``'ode'``, ``'overconstrained'``, ``'underconstrained'`` or
    ``'unsuitably_constrained'``.
    """
    return AnalyserModel.typeAsString(analyser_model.type())
