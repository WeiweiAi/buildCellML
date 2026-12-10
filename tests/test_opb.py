"""The ontology-derived classification must reproduce the original hand-written table."""

import pytest
from legacy_opb_map import OPB_ROLE_MAP

from cellml.opb import (
    Domain,
    OpbOntology,
    PhysicalRole,
    default_ontology,
    lookup_opb,
)

LEGACY_TABLE = OPB_ROLE_MAP

C, T, R, E, H, U = (
    Domain.CHEMICAL,
    Domain.MECHANICAL_TRANSLATIONAL,
    Domain.MECHANICAL_ROTATIONAL,
    Domain.ELECTRICAL,
    Domain.HYDRAULIC,
    Domain.UNKNOWN,
)
EFFORT, QUANTITY = PhysicalRole.EFFORT, PhysicalRole.QUANTITY

# Deliberate differences from the legacy table, each backed by an OPB axiom.
KNOWN_DIFFERENCES = {
    # OPB: Faraday constant hasPhysicalDomain Electrical domain (legacy: UNKNOWN).
    "OPB_00089": (E, QUANTITY),
}


@pytest.mark.parametrize("opb_id", sorted(LEGACY_TABLE))
def test_ontology_reproduces_legacy_table(opb_id):
    expected = KNOWN_DIFFERENCES.get(opb_id, LEGACY_TABLE[opb_id])
    assert lookup_opb(opb_id) == expected, default_ontology().classify(opb_id)


def test_subclasses_inherit_classification():
    opb = default_ontology()
    # Membrane potential is a subclass of Electrical potential; never in the legacy table.
    term = opb.classify("OPB_01058")
    assert (term.label, term.domain, term.role) == ("Membrane potential", E, EFFORT)
    # Torque: role from "Force property", rotational domain from the supplement.
    assert lookup_opb("OPB_01483") == (R, EFFORT)


def test_opb_domain_is_reported_even_when_unmapped():
    term = default_ontology().classify("OPB_00201")  # Heat flow rate
    assert term.opb_domain_label == "Heat kinetic domain"
    assert term.domain is U


def test_id_forms_and_unknown_terms():
    opb = default_ontology()
    a = opb.classify("OPB_00378")
    assert opb.classify("opb:OPB_00378") is a
    assert opb.classify("http://identifiers.org/opb/OPB_00378") is a
    assert opb.classify("http://bhi.washington.edu/OPB#OPB_00378") is a

    missing = opb.classify("OPB_99999")
    assert not missing.is_classified
    assert "OPB_99999" not in opb
    assert not opb.classify("OPB_00295").is_classified  # Spatial area


def test_legacy_role_map_still_importable():
    from cellml.opb import OPB_ROLE_MAP as derived

    assert derived["OPB_00506"] == (E, EFFORT)
    assert len(derived) > len(LEGACY_TABLE)


def test_custom_owl_path_and_errors(tmp_path):
    from importlib import resources

    copy = tmp_path / "opb.owl"
    copy.write_bytes(resources.files("cellml").joinpath("OPB.owl").read_bytes())
    assert OpbOntology(copy).classify("OPB_00509").domain is H

    with pytest.raises(ValueError):
        OpbOntology(tmp_path / "missing.owl")
