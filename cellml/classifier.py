"""
==========
classifier
==========
Classify CellML variables into bond-graph energy domains and roles.

Workflow
--------
1. :class:`SemanticUnitClassifier` reads a *baseline* CellML units file and
   an RDF (Turtle) file that annotates each baseline unit with an OPB term
   (predicate ``SIO_000222``, "is unit of").
2. :class:`SemanticVariableClassifier` takes an analysed model and assigns a
   domain/role to every variable whose units are compatible with a baseline
   unit.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import rdflib
from libcellml import AnalyserModel, Model, Units, Variable

from .analyser import analyser_variables, get_mtype, parse_model
from .opb import Domain, OpbOntology, PhysicalRole, default_ontology
from .utilities import PathLike, is_web_url, write_text
from .viewer import VariableRecord, list_equivalent_variables

__all__ = [
    "Domain",
    "PhysicalRole",
    "DEFAULT_TTL_URL",
    "UnitSignature",
    "VariableSignature",
    "SemanticUnitClassifier",
    "SemanticVariableClassifier",
]

SIO_IS_UNIT_OF = rdflib.URIRef("http://semanticscience.org/resource/SIO_000222")

DEFAULT_TTL_URL = (
    "https://raw.githubusercontent.com/nickerso/cellml-to-fc/refs/heads/main/rdf_unit_cellml.ttl"
)
"""Reference OPB unit annotations; its subjects point at ``baseline_units.cellml``
in the same repository."""


@dataclass
class UnitSignature:
    unit_name: str
    domain: Domain
    role: PhysicalRole
    cellml_units: Units
    opb_id: str


@dataclass
class VariableSignature:
    variable_name: str
    component_name: str
    variable_type: str
    units: str
    domain: str
    role: str
    opb_id: str
    # camelCase kept so the JSON output format is unchanged.
    equivalentVariables: list[VariableRecord] = field(default_factory=list)  # noqa: N815


class SemanticUnitClassifier:
    """Match units against OPB-annotated baseline units.

    Parameters
    ----------
    ttl_path:
        Turtle file (local path or HTTP(S) URL, e.g. :data:`DEFAULT_TTL_URL`)
        with ``<baseline.cellml#units_name> sio:SIO_000222 opb:OPB_xxxxx`` triples.
    baseline_cellml_path:
        CellML file (path or URL) defining the baseline units. If omitted, the
        document referenced by the TTL subjects is used; relative subjects
        are resolved against ``ttl_path``, so a TTL fetched from a URL finds
        its sibling ``baseline_units.cellml`` automatically.
    opb:
        The OPB ontology used to turn an OPB term into a domain and role.
        Defaults to the copy shipped with the package
        (:func:`cellml.opb.default_ontology`).

    Raises
    ------
    ValueError
        If either file cannot be read or parsed, or the baseline file cannot
        be inferred.
    """

    def __init__(
        self,
        ttl_path: PathLike = DEFAULT_TTL_URL,
        baseline_cellml_path: PathLike | None = None,
        opb: OpbOntology | None = None,
    ) -> None:
        self.signatures: list[UnitSignature] = []
        self.opb = opb if opb is not None else default_ontology()
        # Keep a reference to the baseline model: libcellml units only hold a
        # weak reference to their parent model, which unit compatibility
        # checks need to resolve user-defined units.
        self._baseline_model: Model | None = None

        graph = self._load_graph(ttl_path)
        if baseline_cellml_path is None:
            baseline_cellml_path = self._infer_baseline_path(graph, ttl_path)
        self.baseline_cellml_path = baseline_cellml_path
        self._build_unit_signatures(baseline_cellml_path, self._unit_to_opb(graph))

    @staticmethod
    def _load_graph(ttl_path: PathLike) -> rdflib.Graph:
        graph = rdflib.Graph()
        location = str(ttl_path) if is_web_url(ttl_path) else Path(ttl_path).resolve().as_uri()
        try:
            graph.parse(location, format="turtle")
        except Exception as err:  # rdflib raises many unrelated types
            raise ValueError(f"Failed to parse TTL annotations '{ttl_path}': {err}") from err
        return graph

    @staticmethod
    def _infer_baseline_path(graph: rdflib.Graph, ttl_path: PathLike) -> str:
        documents = {
            str(subject).rsplit("#", 1)[0]
            for subject, _, _ in graph.triples((None, SIO_IS_UNIT_OF, None))
        }
        if len(documents) != 1:
            raise ValueError(
                f"Cannot infer the baseline CellML file from '{ttl_path}' "
                f"(found {sorted(documents) or 'no'} documents); pass baseline_cellml_path."
            )
        document = documents.pop()
        if document.startswith("file:"):
            return url2pathname(urlparse(document).path)
        return document

    @staticmethod
    def _unit_to_opb(graph: rdflib.Graph) -> dict[str, str]:
        unit_to_opb: dict[str, str] = {}
        for subject, _, obj in graph.triples((None, SIO_IS_UNIT_OF, None)):
            # .../baseline_units.cellml#J_per_mol -> J_per_mol
            unit_name = str(subject).rsplit("#", 1)[-1]
            # http://identifiers.org/opb/OPB_00378 -> OPB_00378 (also handles opb:OPB_00378)
            opb_id = str(obj).rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
            unit_to_opb[unit_name] = opb_id
        return unit_to_opb

    def _build_unit_signatures(
        self, baseline_cellml_path: PathLike, unit_to_opb: dict[str, str]
    ) -> None:
        baseline_model, issues = parse_model(baseline_cellml_path)
        if baseline_model is None:
            raise ValueError(f"Failed to parse baseline CellML model:\n{issues}")
        self._baseline_model = baseline_model

        for i in range(baseline_model.unitsCount()):
            units = baseline_model.units(i)
            opb_id = unit_to_opb.get(units.name())
            if opb_id is None:
                continue
            term = self.opb.classify(opb_id)
            if not term.is_classified:
                continue
            self.signatures.append(
                UnitSignature(
                    unit_name=units.name(),
                    domain=term.domain,
                    role=term.role,
                    cellml_units=units,
                    opb_id=term.opb_id,
                )
            )

    def classify_units(self, units: Units | None) -> tuple[Domain, PhysicalRole, str]:
        """Return ``(domain, role, opb_id)`` for the first compatible baseline unit."""
        if units is not None:
            for sig in self.signatures:
                if Units.compatible(units, sig.cellml_units):
                    return sig.domain, sig.role, sig.opb_id
        return Domain.UNKNOWN, PhysicalRole.UNCLASSIFIED, ""

    def classify_variable(self, target_var: Variable) -> tuple[Domain, PhysicalRole, str]:
        """Classify a variable from any CellML model by its units."""
        return self.classify_units(target_var.units())


class SemanticVariableClassifier:
    """Classify every variable of an analysed model."""

    def __init__(
        self, semantic_classifier: SemanticUnitClassifier, analyser_model: AnalyserModel
    ) -> None:
        self.semantic_classifier = semantic_classifier
        self.analyser_model = analyser_model

    def classify_variables(self) -> list[VariableSignature]:
        """Classify every analysed variable.

        That is the variable of integration (if any), states, constants,
        computed constants, algebraic and external variables.

        Raises
        ------
        ValueError
            If the analyser model is not valid.
        """
        if not self.analyser_model.isValid():
            raise ValueError(f"The model is {get_mtype(self.analyser_model)}.")

        signatures: list[VariableSignature] = []
        for analyser_var in analyser_variables(self.analyser_model):
            variable = analyser_var.variable()
            domain, role, opb_id = self.semantic_classifier.classify_variable(variable)
            parent = variable.parent()
            units = variable.units()
            signatures.append(
                VariableSignature(
                    variable_name=variable.name(),
                    component_name=parent.name() if parent is not None else "",
                    variable_type=analyser_var.typeAsString(analyser_var.type()),
                    units=units.name() if units is not None else "",
                    domain=domain.name,
                    role=role.name,
                    opb_id=opb_id,
                    equivalentVariables=list_equivalent_variables(variable),
                )
            )
        return signatures

    @staticmethod
    def save_variable_signatures_to_json(
        variable_signatures: list[VariableSignature],
        output_path: PathLike,
        overwrite: bool = False,
    ) -> Path:
        """Save ``variable_signatures`` as a JSON list and return the output path.

        Raises
        ------
        FileExistsError
            If ``output_path`` exists and ``overwrite`` is ``False``.
        """
        payload = [asdict(sig) for sig in variable_signatures]
        return write_text(
            output_path, json.dumps(payload, ensure_ascii=False, indent=4), overwrite=overwrite
        )
