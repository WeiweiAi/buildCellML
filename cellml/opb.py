"""
===
opb
===
Bond-graph classification of Ontology of Physics for Biology (OPB) terms,
derived from the OPB ontology itself (``OPB.owl``, shipped with the package).

How a term is classified
------------------------
**Role** (effort, flow, quantity, ...) comes from the class hierarchy: walk up
``rdfs:subClassOf`` from the term and take the nearest class listed in
:data:`ROLE_ANCHORS`. For example *Chemical potential* is a *Flow-driving
potential*, which is a *Force property*, which is anchored to ``EFFORT``.

**Domain** comes from OPB's ``hasPhysicalDomain`` axioms: walk up from the
term and take the nearest class that carries one. The OPB domain class (for
example *Fluid kinetic domain*) is then translated to a :class:`Domain` via
:data:`DOMAIN_ANCHORS`.

What is *not* in the ontology
-----------------------------
A few facts cannot be read from OPB and are stated explicitly, in two small
tables that are the only hand-maintained knowledge left:

* :data:`DOMAIN_SUPPLEMENTS` - classes where OPB has no (or too coarse a)
  ``hasPhysicalDomain`` axiom, e.g. *Electrical potential*, and the
  rotational/translational split that OPB does not make.
* :data:`ROLE_SUPPLEMENTS` - bond-graph conventions for non-dynamical
  properties (temperature as effort, entropy flow as flow, ...).

Both are inherited by subclasses exactly like the ontology's own axioms, and
the nearest ancestor wins.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum, auto
from functools import lru_cache
from importlib import resources

import rdflib
from rdflib import OWL, RDF, RDFS

from .utilities import PathLike

__all__ = [
    "Domain",
    "PhysicalRole",
    "OpbTerm",
    "OpbOntology",
    "default_ontology",
    "lookup_opb",
    "ROLE_ANCHORS",
    "ROLE_SUPPLEMENTS",
    "DOMAIN_ANCHORS",
    "DOMAIN_SUPPLEMENTS",
    "OPB_ROLE_MAP",
]

OPB_NAMESPACE = "http://bhi.washington.edu/OPB#"
HAS_PHYSICAL_DOMAIN = "OPB_00320"


class Domain(Enum):
    """Energy domain of a physical quantity."""

    CHEMICAL = auto()
    MECHANICAL_TRANSLATIONAL = auto()
    MECHANICAL_ROTATIONAL = auto()
    ELECTRICAL = auto()
    HYDRAULIC = auto()
    UNKNOWN = auto()


class PhysicalRole(Enum):
    """Bond-graph role of a physical quantity."""

    EFFORT = auto()
    FLOW = auto()
    QUANTITY = auto()
    MOMENTUM = auto()
    POWER = auto()
    ENERGY = auto()
    SIGNAL = auto()
    UNCLASSIFIED = auto()


# --- Knowledge read from the ontology's structure ---------------------------

ROLE_ANCHORS: dict[str, PhysicalRole] = {
    "OPB_00574": PhysicalRole.EFFORT,    # Force property
    "OPB_00573": PhysicalRole.FLOW,      # Flow rate property
    "OPB_01314": PhysicalRole.QUANTITY,  # Amount property
    "OPB_00480": PhysicalRole.MOMENTUM,  # Momentum property
}
"""OPB upper-level dynamical property classes and the bond-graph role of
everything beneath them."""

DOMAIN_ANCHORS: dict[str, Domain] = {
    "OPB_00435": Domain.CHEMICAL,                  # Chemical kinetic domain
    "OPB_00380": Domain.HYDRAULIC,                 # Fluid kinetic domain (incl. liquid, gas)
    "OPB_01011": Domain.ELECTRICAL,                # Electrical domain
    "OPB_00195": Domain.MECHANICAL_TRANSLATIONAL,  # Solid mechanical domain
    "OPB_01477": Domain.MECHANICAL_TRANSLATIONAL,  # Lineal mechanic domain
    "OPB_01481": Domain.MECHANICAL_ROTATIONAL,     # Rotational mechanic domain
}
"""OPB domain classes (the targets of ``hasPhysicalDomain``) and the
:class:`Domain` they correspond to. OPB domains not listed here (diffusion,
electrochemical, heat, thermodynamical, magnetic, spatial) map to
``Domain.UNKNOWN``; the OPB domain is still reported in
:attr:`OpbTerm.opb_domain`."""

# --- Knowledge the ontology does not hold -----------------------------------

DOMAIN_SUPPLEMENTS: dict[str, Domain] = {
    # OPB has no hasPhysicalDomain axiom on these classes or their ancestors.
    "OPB_00506": Domain.ELECTRICAL,  # Electrical potential (and Membrane potential)
    "OPB_00154": Domain.HYDRAULIC,   # Fluid volume
    # OPB places these in the undivided "Solid mechanical domain".
    "OPB_01483": Domain.MECHANICAL_ROTATIONAL,  # Rotational mechanical force (torque)
    "OPB_01654": Domain.MECHANICAL_ROTATIONAL,  # Joint velocity (angular, rotational)
    "OPB_01398": Domain.MECHANICAL_ROTATIONAL,  # Joint displacement (angular, rotational)
    "OPB_00163": Domain.MECHANICAL_ROTATIONAL,  # Rotational momentum
}

ROLE_SUPPLEMENTS: dict[str, PhysicalRole] = {
    # Thermodynamic properties sit outside OPB's dynamical-property hierarchy;
    # these follow the usual thermal bond-graph convention.
    "OPB_00293": PhysicalRole.EFFORT,    # Temperature
    "OPB_00565": PhysicalRole.QUANTITY,  # Entropy amount
    "OPB_00564": PhysicalRole.FLOW,      # Entropy flow rate
    "OPB_00562": PhysicalRole.ENERGY,    # Energy amount
    "OPB_00563": PhysicalRole.POWER,     # Energy flow rate
    # Modelling choices carried over from the original hand-written table.
    "OPB_00402": PhysicalRole.QUANTITY,  # Temporal location (time)
    "OPB_00410": PhysicalRole.QUANTITY,  # Ideal gas constant
    "OPB_00089": PhysicalRole.QUANTITY,  # Faraday constant
}


@dataclass(frozen=True)
class OpbTerm:
    """The bond-graph classification of one OPB term."""

    opb_id: str
    label: str
    domain: Domain
    role: PhysicalRole
    opb_domain: str = ""
    """OPB id of the physical domain found in the ontology (``""`` if none)."""
    opb_domain_label: str = ""

    @property
    def is_classified(self) -> bool:
        return self.domain is not Domain.UNKNOWN or self.role is not PhysicalRole.UNCLASSIFIED


def _short(iri: object) -> str:
    return str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1].rsplit(":", 1)[-1]


class OpbOntology:
    """The parts of OPB needed for classification, loaded from an OWL file.

    Parameters
    ----------
    owl_path:
        An OPB OWL (RDF/XML) file. Defaults to the copy shipped with the package.

    Raises
    ------
    ValueError
        If the file cannot be parsed or contains no OPB classes.
    """

    def __init__(self, owl_path: PathLike | None = None) -> None:
        graph = rdflib.Graph()
        try:
            if owl_path is None:
                source = resources.files(__package__).joinpath("OPB.owl")
                graph.parse(data=source.read_bytes(), format="xml")
            else:
                graph.parse(str(owl_path), format="xml")
        except Exception as err:  # rdflib/xml raise many unrelated types
            raise ValueError(f"Failed to load the OPB ontology from '{owl_path}': {err}") from err

        self._labels: dict[str, str] = {}
        self._parents: dict[str, list[str]] = {}
        self._domains: dict[str, list[str]] = {}
        has_domain = rdflib.URIRef(OPB_NAMESPACE + HAS_PHYSICAL_DOMAIN)

        for cls in graph.subjects(RDF.type, OWL.Class):
            if not isinstance(cls, rdflib.URIRef):
                continue
            cid = _short(cls)
            label = graph.value(cls, RDFS.label)
            self._labels[cid] = str(label) if label is not None else ""
            parents, domains = [], []
            for parent in graph.objects(cls, RDFS.subClassOf):
                if isinstance(parent, rdflib.URIRef):
                    parents.append(_short(parent))
                elif graph.value(parent, OWL.onProperty) == has_domain:
                    target = graph.value(parent, OWL.onClass) or graph.value(
                        parent, OWL.someValuesFrom
                    )
                    if isinstance(target, rdflib.URIRef):
                        domains.append(_short(target))
            self._parents[cid] = sorted(parents)
            if domains:
                self._domains[cid] = sorted(domains)

        if not self._labels:
            raise ValueError(f"No OWL classes found in the OPB ontology '{owl_path}'.")
        self._cache: dict[str, OpbTerm] = {}

    # -- hierarchy ----------------------------------------------------------
    def __contains__(self, opb_id: object) -> bool:
        return _short(opb_id) in self._labels

    def __len__(self) -> int:
        return len(self._labels)

    def label(self, opb_id: str) -> str:
        """Return the ``rdfs:label`` of a term (``""`` if unknown)."""
        return self._labels.get(_short(opb_id), "")

    def lineage(self, opb_id: str) -> list[str]:
        """Return the term followed by its ancestors, nearest first."""
        start = _short(opb_id)
        if start not in self._labels:
            return []
        ordered, queue, seen = [], [start], {start}
        while queue:
            current = queue.pop(0)
            ordered.append(current)
            for parent in self._parents.get(current, ()):
                if parent not in seen:
                    seen.add(parent)
                    queue.append(parent)
        return ordered

    # -- classification -----------------------------------------------------
    def _role(self, lineage: list[str]) -> PhysicalRole:
        for cid in lineage:
            if cid in ROLE_SUPPLEMENTS:
                return ROLE_SUPPLEMENTS[cid]
            if cid in ROLE_ANCHORS:
                return ROLE_ANCHORS[cid]
        return PhysicalRole.UNCLASSIFIED

    def _domain(self, lineage: list[str]) -> tuple[Domain, str]:
        for cid in lineage:
            if cid in DOMAIN_SUPPLEMENTS:
                return DOMAIN_SUPPLEMENTS[cid], ""
            if cid in self._domains:
                opb_domain = self._domains[cid][0]
                for domain_cls in self.lineage(opb_domain) or [opb_domain]:
                    if domain_cls in DOMAIN_ANCHORS:
                        return DOMAIN_ANCHORS[domain_cls], opb_domain
                return Domain.UNKNOWN, opb_domain
        return Domain.UNKNOWN, ""

    def classify(self, opb_id: str) -> OpbTerm:
        """Classify an OPB term.

        ``opb_id`` may be ``"OPB_00378"``, ``"opb:OPB_00378"`` or a full IRI.
        Unknown terms are returned as ``UNKNOWN`` / ``UNCLASSIFIED``.
        """
        cid = _short(opb_id)
        if cid not in self._cache:
            lineage = self.lineage(cid)
            domain, opb_domain = self._domain(lineage)
            self._cache[cid] = OpbTerm(
                opb_id=cid,
                label=self.label(cid),
                domain=domain,
                role=self._role(lineage),
                opb_domain=opb_domain,
                opb_domain_label=self.label(opb_domain) if opb_domain else "",
            )
        return self._cache[cid]

    def classified_terms(self) -> Iterator[OpbTerm]:
        """Yield every term of the ontology that has a domain or a role."""
        for cid in sorted(self._labels):
            term = self.classify(cid)
            if term.is_classified:
                yield term


@lru_cache(maxsize=1)
def default_ontology() -> OpbOntology:
    """Return the OPB ontology shipped with the package (loaded once)."""
    return OpbOntology()


def lookup_opb(opb_id: str) -> tuple[Domain, PhysicalRole]:
    """Return ``(domain, role)`` for an OPB id, or ``(UNKNOWN, UNCLASSIFIED)``."""
    term = default_ontology().classify(opb_id)
    return term.domain, term.role


def __getattr__(name: str):
    # Backwards compatibility: the old hard-coded table, now derived on demand.
    if name == "OPB_ROLE_MAP":
        table = {t.opb_id: (t.domain, t.role) for t in default_ontology().classified_terms()}
        globals()[name] = table
        return table
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
