"""
=====
coder
=====
Serialise CellML models and generate code from them.

Unlike the pipeline functions in :mod:`cellml.analyser`, the functions here
perform side effects (writing files) and therefore **raise** on failure:

* :class:`~cellml.issues.CellMLError` when a CellML step fails,
* :class:`FileExistsError` when the output exists and ``overwrite`` is false.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from libcellml import AnalyserModel, Generator, GeneratorProfile, Model, Printer

from .analyser import analyse_model_full, flatten_model, parse_model
from .issues import CellMLError, IssueLog
from .utilities import PathLike, base_dir_of, write_text

__all__ = [
    "print_model",
    "write_cellml",
    "write_flat_cellml",
    "generate_code",
    "write_python_code",
    "convert_to_cellml2",
]

logger = logging.getLogger(__name__)

_PROFILES = {
    "python": GeneratorProfile.Profile.PYTHON,
    "c": GeneratorProfile.Profile.C,
}


def print_model(model: Model) -> str:
    """Serialise ``model`` to a CellML 2.0 string."""
    return Printer().printModel(model)


def write_cellml(model: Model, full_path: PathLike, overwrite: bool = False) -> Path:
    """Write ``model`` to a CellML 2.0 file and return the written path."""
    return write_text(full_path, print_model(model), overwrite=overwrite)


def write_flat_cellml(
    model: Model,
    full_path: PathLike,
    base_dir: PathLike,
    strict_mode: bool = True,
    overwrite: bool = False,
) -> Path:
    """Flatten ``model`` (resolving imports relative to ``base_dir``) and write it.

    Raises
    ------
    CellMLError
        If the model cannot be flattened.
    """
    flat_model, issues = flatten_model(model, base_dir, strict_mode)
    if flat_model is None:
        raise CellMLError("Unable to flatten the model.", issues)
    return write_cellml(flat_model, full_path, overwrite=overwrite)


def generate_code(analyser_model: AnalyserModel, language: str = "python") -> str:
    """Generate implementation code for an analysed model.

    Parameters
    ----------
    language:
        ``'python'`` (default) or ``'c'``.
    """
    try:
        profile = GeneratorProfile(_PROFILES[language.lower()])
    except KeyError:
        raise ValueError(
            f"Unsupported language '{language}'. Choose from {sorted(_PROFILES)}."
        ) from None
    return Generator().implementationCode(analyser_model, profile)


def write_python_code(
    analyser_model: AnalyserModel, full_path: PathLike, overwrite: bool = False
) -> Path:
    """Generate Python code for ``analyser_model`` and write it to ``full_path``."""
    return write_text(full_path, generate_code(analyser_model, "python"), overwrite=overwrite)


def convert_to_cellml2(
    old_path: PathLike,
    new_path: PathLike,
    external_variables_info: Mapping[Any, Mapping[str, str]]
    | Iterable[Mapping[str, str]]
    | None = None,
    strict_mode: bool = True,
    py_full_path: PathLike | None = None,
    base_dir: PathLike | None = None,
    overwrite: bool = False,
) -> IssueLog:
    """Convert a CellML 1.x model to CellML 2.0, then analyse it.

    Parameters
    ----------
    old_path:
        CellML 1.x file (local path or URL).
    new_path:
        Output CellML 2.0 file.
    external_variables_info:
        ``{id: {'component': ..., 'name': ...}}`` external variables.
    strict_mode:
        Whether imported models must be CellML 2.0 when analysing.
    py_full_path:
        If given and the analysis succeeds, Python code is written here.
    base_dir:
        Directory that imports are resolved against when analysing.
        Defaults to the directory (or URL prefix) of ``old_path``. If the
        imported files there are CellML 1.x, pass ``strict_mode=False``.
    overwrite:
        Overwrite existing output files.

    Returns
    -------
    IssueLog
        All issues from parsing and analysis. Analysis failures are reported
        here (the CellML 2.0 file is still written); check ``has_errors``.

    Raises
    ------
    CellMLError
        If the source model cannot be parsed.
    """
    model, issues = parse_model(old_path, strict_mode=False)
    if model is None:
        raise CellMLError(f"Unable to parse the model from {old_path}.", issues)

    written = write_cellml(model, new_path, overwrite=overwrite)
    analyser_model, analyse_issues = analyse_model_full(
        model,
        base_dir if base_dir is not None else base_dir_of(old_path),
        external_variables_info,
        strict_mode,
    )
    issues += analyse_issues

    if analyser_model is None:
        logger.warning("Model written to %s but analysis failed.", written)
    elif py_full_path is not None:
        write_python_code(analyser_model, py_full_path, overwrite=overwrite)
    return issues
