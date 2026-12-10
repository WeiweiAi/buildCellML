"""
buildcellml - tools for working with CellML models on top of libcellml.

Submodules
----------
analyser    parse, validate, resolve imports, flatten and analyse models
annotator   manage element IDs and look elements up by ID
classifier  classify variables into bond-graph domains/roles via OPB annotations
opb         map OPB ontology terms to a domain and role
coder       write CellML files and generate Python/C code
viewer      inspect component hierarchies and equivalent variables (text)
graph       interactive graph view of a model's structure (HTML)
issues      structured issue reporting (IssueLog, CellMLError)
utilities   file/URL helpers
cli         the ``buildcellml`` command
"""

from importlib.metadata import PackageNotFoundError, version

from .analyser import (
    analyse_model,
    analyse_model_full,
    analyser_variables,
    download_model,
    find_external_variables,
    flatten_model,
    get_mtype,
    parse_model,
    parse_model_string,
    resolve_imports,
    validate_model,
)
from .classifier import (
    Domain,
    PhysicalRole,
    SemanticUnitClassifier,
    SemanticVariableClassifier,
    VariableSignature,
)
from .coder import (
    convert_to_cellml2,
    generate_code,
    print_model,
    write_cellml,
    write_flat_cellml,
    write_python_code,
)
from .graph import ModelGraph, build_model_graph
from .issues import CellMLError, CellMLIssue, IssueLog, Level
from .utilities import base_dir_of

try:
    __version__ = version("buildcellml")
except PackageNotFoundError:  # running from a source checkout without installation
    __version__ = "0.0.0+unknown"

__all__ = [
    "__version__",
    # analyser
    "parse_model",
    "parse_model_string",
    "validate_model",
    "resolve_imports",
    "flatten_model",
    "analyse_model",
    "analyse_model_full",
    "get_mtype",
    "analyser_variables",
    "find_external_variables",
    "download_model",
    # classifier
    "Domain",
    "PhysicalRole",
    "SemanticUnitClassifier",
    "SemanticVariableClassifier",
    "VariableSignature",
    # coder
    "print_model",
    "write_cellml",
    "write_flat_cellml",
    "generate_code",
    "write_python_code",
    "convert_to_cellml2",
    # graph
    "build_model_graph",
    "ModelGraph",
    # issues
    "IssueLog",
    "CellMLIssue",
    "CellMLError",
    "Level",
    # utilities
    "base_dir_of",
]
