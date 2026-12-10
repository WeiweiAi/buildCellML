"""
The original hand-written OPB mapping (buildcellml v0.1), kept verbatim.

It is no longer used by the package: ``cellml.opb`` now derives the mapping
from the OPB ontology. This table is the reference that ``test_opb.py``
checks the ontology-derived classification against.
"""

from cellml.opb import Domain, PhysicalRole

# Lookup dictionary mapping OPB IDs to Bond Graph energy identities
OPB_ROLE_MAP: dict[str, tuple[Domain, PhysicalRole]] = {

    # Chemical Domain
    "OPB_00378": (Domain.CHEMICAL, PhysicalRole.EFFORT),      # Chemical potential (J/mol)
    "OPB_00592": (Domain.CHEMICAL, PhysicalRole.FLOW),        # Chemical amount flow rate (fmol/s)
    "OPB_00593": (Domain.CHEMICAL, PhysicalRole.FLOW),        # Chemical amount density flow rate (mM/s, mol/m2/s,mol/m/s)
    "OPB_00425": (Domain.CHEMICAL, PhysicalRole.QUANTITY),    # Molar amount of chemical (fmol)
    "OPB_01528": (Domain.CHEMICAL, PhysicalRole.QUANTITY),    # Lineal concentration of chemical (mol/m)
    "OPB_01529": (Domain.CHEMICAL, PhysicalRole.QUANTITY),    # Areal concentration of chemical (mol/m2)
    "OPB_00340": (Domain.CHEMICAL, PhysicalRole.QUANTITY),    # Concentration of chemical (mM, mol/m3)

    # Mechanical Translational Domain
    "OPB_01482": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.EFFORT),   # Lineal mechanical force (N, J/m)
    "OPB_01053": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.EFFORT),     # Mechanical stress (J/m2)
    "OPB_00251": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.FLOW),     # Lineal translational velocity (m/s)
    "OPB_01220": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.FLOW),     # Material flow rate (kg/s)
    "OPB_00033": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.MOMENTUM), # Translational momentum (kg*m/s, N*s)
    "OPB_00269": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.QUANTITY), # Translational displacement (m)
    "OPB_01226": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.QUANTITY), # Mass of solid entity (kg)
    "OPB_01597": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.QUANTITY), # Lineal density of mass (kg/m)
    "OPB_01593": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.QUANTITY), # Areal density of mass (kg/m2)
    "OPB_01619": (Domain.MECHANICAL_TRANSLATIONAL, PhysicalRole.QUANTITY), # Volumnal density of matter (kg/m3)

    # Mechanical Rotational Domain
    "OPB_01656": (Domain.MECHANICAL_ROTATIONAL, PhysicalRole.FLOW),        # Joint rotational velocity(rad/s)
    #"OPB_01483": (Domain.MECHANICAL_ROTATIONAL, PhysicalRole.EFFORT),      # Rotational mechanical force  Torque, N*m
    "OPB_00163": (Domain.MECHANICAL_ROTATIONAL, PhysicalRole.MOMENTUM),    # Rotational momentum (N*m*s)
    "OPB_01434": (Domain.MECHANICAL_ROTATIONAL, PhysicalRole.QUANTITY),    # Joint rotational displacement (rad)

    # Electrical Domain
    "OPB_00506": (Domain.ELECTRICAL, PhysicalRole.EFFORT),   # Electrical potential (mV)
    "OPB_00318": (Domain.ELECTRICAL, PhysicalRole.FLOW),     # Charge flow rate (fA:C/s,C_per_m_s, C_per_m2_s, C_per_m3_s)
    "OPB_01521": (Domain.ELECTRICAL, PhysicalRole.MOMENTUM), # A momentum property that is proportional to the temporal differential of an electrical current, A/s
    "OPB_00411": (Domain.ELECTRICAL, PhysicalRole.QUANTITY), # Charge amount (fC)
    "OPB_01239": (Domain.ELECTRICAL, PhysicalRole.QUANTITY), # Charge lineal density (C/m)
    "OPB_01238": (Domain.ELECTRICAL, PhysicalRole.QUANTITY), # Charge areal density (C/m2)
    "OPB_01237": (Domain.ELECTRICAL, PhysicalRole.QUANTITY), # Charge volumetric density (C/m3)

    # Hydraulic Domain
    "OPB_00509": (Domain.HYDRAULIC, PhysicalRole.EFFORT),   # Fluid pressure (Pa, J/m3, N/m2)
    "OPB_00299": (Domain.HYDRAULIC, PhysicalRole.FLOW),     # Fluid flow rate (m3/s)
    "OPB_00073": (Domain.HYDRAULIC, PhysicalRole.MOMENTUM), # A momentum property that is proportional to the temporal differential of an fluid flow rate, L/s2
    "OPB_00154": (Domain.HYDRAULIC, PhysicalRole.QUANTITY), # Spatial amount, Fluid volume, L

    # General Domain
    "OPB_00402": (Domain.UNKNOWN, PhysicalRole.QUANTITY),      # Time
    "OPB_00293": (Domain.UNKNOWN, PhysicalRole.EFFORT),        # Temperature (K)
    "OPB_00562": (Domain.UNKNOWN, PhysicalRole.ENERGY),        # Energy (J)
    "OPB_00563": (Domain.UNKNOWN, PhysicalRole.POWER),         # Power (mW)
    "OPB_00100": (Domain.UNKNOWN, PhysicalRole.QUANTITY),      # Thermodynamic entropy amount, J/K
    "OPB_00564": (Domain.UNKNOWN, PhysicalRole.FLOW),          # Thermodynamic entropy flow, J/K/s
    "OPB_00410": (Domain.UNKNOWN, PhysicalRole.QUANTITY),      # Ideal gas constant
    "OPB_00089": (Domain.UNKNOWN, PhysicalRole.QUANTITY),      # Faraday constant
}
