"""24-Bus, 38-Line, 32-Generator ERCOT-Calibrated 4-Zone Nodal Grid Specification."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from nodex.native import compute_network_matrices


GEN_TYPE_BASE = 0
GEN_TYPE_WIND = 1
GEN_TYPE_SOLAR = 2
GEN_TYPE_GAS = 3

ZONE_NAMES = ("West Wind", "North Hub", "Houston AI", "South Coast")


@dataclass
class GridSpec:
    n_buses: int
    n_lines: int
    n_gens: int
    bus_names: list[str]
    bus_zones: np.ndarray        # int32 [n_buses]
    bus_xy: np.ndarray           # float64 [n_buses, 2] normalized [0, 1]
    base_demand: np.ndarray      # float64 [n_buses] MW
    from_bus: np.ndarray         # int32 [n_lines]
    to_bus: np.ndarray           # int32 [n_lines]
    susceptance: np.ndarray      # float64 [n_lines]
    fmax: np.ndarray             # float64 [n_lines] MW
    line_names: list[str]
    line_outage_prob: np.ndarray # float64 [n_lines]
    gen_names: list[str]
    gen_bus: np.ndarray          # int32 [n_gens]
    gen_cap: np.ndarray          # float64 [n_gens] MW
    gen_cost: np.ndarray         # float64 [n_gens] $/MWh at ref gas $3.20/MMBtu
    gen_type: np.ndarray         # int32 [n_gens]
    gen_for: np.ndarray          # float64 [n_gens]
    ptdf: np.ndarray             # float64 [n_lines, n_buses]
    lodf: np.ndarray             # float64 [n_lines, n_lines]
    is_bridge: np.ndarray        # int32 [n_lines]
    ftr_paths: list[dict]


def build_ercot_24bus() -> GridSpec:
    bus_names = [
        "W_Panhandle", "W_Sweetwater", "W_McCamey", "W_Pecos", "W_Abilene", "W_Odessa",
        "N_Comanche", "N_DFW_West", "N_DFW_North", "N_Dallas", "N_Temple", "N_Waco",
        "H_Cypress", "H_Katy", "H_AI_Campus1", "H_AI_Campus2", "H_ShipChan", "H_Galveston",
        "S_SanAntonio", "S_Austin", "S_Corpus", "S_Victoria", "S_BayCity", "S_Laredo",
    ]
    bus_zones = np.array([0] * 6 + [1] * 6 + [2] * 6 + [3] * 6, dtype=np.int32)
    bus_xy = np.array(
        [
            [0.10, 0.16], [0.22, 0.24], [0.12, 0.36], [0.09, 0.52], [0.30, 0.28], [0.24, 0.44],
            [0.44, 0.14], [0.54, 0.20], [0.66, 0.15], [0.69, 0.29], [0.53, 0.37], [0.63, 0.41],
            [0.77, 0.45], [0.88, 0.47], [0.78, 0.59], [0.89, 0.62], [0.93, 0.74], [0.81, 0.79],
            [0.34, 0.65], [0.47, 0.60], [0.42, 0.84], [0.57, 0.74], [0.66, 0.77], [0.30, 0.87],
        ],
        dtype=np.float64,
    )

    # Mid-day reference nodal loads (MW) including Houston AI-datacenter demand pocket
    base_demand = np.array(
        [
            35.0, 42.0, 45.0, 52.0, 46.0, 50.0,
            165.0, 210.0, 225.0, 235.0, 170.0, 160.0,
            204.75, 236.25, 299.25, 346.5, 257.25, 215.25,
            145.0, 165.0, 130.0, 135.0, 115.0, 105.0,
        ],
        dtype=np.float64,
    )

    edges = [
        # West internal (8)
        (0, 1, 14.0, 520.0, "W-Pan-Sweet"),
        (1, 2, 15.0, 520.0, "W-Sweet-McC"),
        (2, 3, 12.0, 480.0, "W-McC-Pecos"),
        (3, 4, 16.0, 550.0, "W-Pecos-Abi"),
        (4, 5, 13.0, 500.0, "W-Abi-Ode"),
        (0, 2, 10.0, 460.0, "W-Pan-McC"),
        (2, 4, 11.0, 480.0, "W-McC-Abi"),
        (3, 5, 12.0, 500.0, "W-Pecos-Ode"),
        # North internal (7)
        (6, 7, 18.0, 750.0, "N-Com-DFWW"),
        (7, 8, 16.0, 720.0, "N-DFWW-DFWN"),
        (8, 9, 17.0, 740.0, "N-DFWN-Dal"),
        (9, 10, 15.0, 700.0, "N-Dal-Tem"),
        (10, 11, 16.0, 720.0, "N-Tem-Wac"),
        (6, 8, 12.0, 650.0, "N-Com-DFWN"),
        (8, 10, 14.0, 680.0, "N-DFWN-Tem"),
        # Houston internal (7)
        (12, 13, 20.0, 620.0, "H-Cyp-Katy"),
        (13, 14, 22.0, 640.0, "H-Katy-AI1"),
        (14, 15, 19.0, 580.0, "H-AI1-AI2"),
        (15, 16, 18.0, 560.0, "H-AI2-Ship"),
        (16, 17, 21.0, 620.0, "H-Ship-Galv"),
        (12, 14, 15.0, 540.0, "H-Cyp-AI1"),
        (14, 16, 16.0, 560.0, "H-AI1-Ship"),
        # South internal (7)
        (18, 19, 16.0, 600.0, "S-SA-Aus"),
        (19, 20, 14.0, 580.0, "S-Aus-Cor"),
        (20, 21, 15.0, 600.0, "S-Cor-Vic"),
        (21, 22, 17.0, 620.0, "S-Vic-Bay"),
        (22, 23, 15.0, 580.0, "S-Bay-Lar"),
        (18, 20, 12.0, 520.0, "S-SA-Cor"),
        (20, 22, 13.0, 540.0, "S-Cor-Bay"),
        # West -> North export interface (3)
        (4, 6, 9.5, 470.0, "IF-W_Abi-N_Com"),
        (5, 7, 9.0, 450.0, "IF-W_Ode-N_DFWW"),
        (5, 8, 8.5, 460.0, "IF-W_Ode-N_DFWN"),
        # North -> Houston constrained 345kV import corridors (3)
        (9, 12, 11.0, 335.0, "IF-N_Dal-H_Cyp"),
        (10, 14, 10.5, 320.0, "IF-N_Tem-H_AI1"),
        (11, 15, 10.0, 330.0, "IF-N_Wac-H_AI2"),
        # South -> Houston import corridors (2)
        (21, 15, 9.5, 355.0, "IF-S_Vic-H_AI2"),
        (22, 16, 9.0, 335.0, "IF-S_Bay-H_Ship"),
        # North <-> South backbone tie (1)
        (11, 19, 8.5, 420.0, "IF-N_Wac-S_Aus"),
    ]

    from_bus = np.array([e[0] for e in edges], dtype=np.int32)
    to_bus = np.array([e[1] for e in edges], dtype=np.int32)
    susceptance = np.array([e[2] for e in edges], dtype=np.float64)
    fmax = np.array([e[3] for e in edges], dtype=np.float64)
    line_names = [e[4] for e in edges]

    # Base hourly forced outage probability per line (higher on long West/North 345kV ties)
    line_outage_prob = np.full(len(edges), 0.0008, dtype=np.float64)
    line_outage_prob[29:37] = 0.0032  # inter-zonal 345kV ties carry real weather trip exposure

    gens = [
        # West Wind (negative PTC offers) & Solar
        ("W_Wind_Pan1", 0, 340.0, -21.0, GEN_TYPE_WIND, 0.025),
        ("W_Wind_Sweet", 1, 350.0, -19.2, GEN_TYPE_WIND, 0.025),
        ("W_Wind_McC", 2, 310.0, -17.5, GEN_TYPE_WIND, 0.025),
        ("W_Wind_Pecos", 3, 360.0, -15.8, GEN_TYPE_WIND, 0.025),
        ("W_Wind_Abi", 4, 290.0, -13.9, GEN_TYPE_WIND, 0.025),
        ("W_Solar_Pan", 0, 270.0, -2.5, GEN_TYPE_SOLAR, 0.015),
        ("W_Solar_McC", 2, 280.0, -1.8, GEN_TYPE_SOLAR, 0.015),
        ("W_Solar_Ode", 5, 250.0, -1.1, GEN_TYPE_SOLAR, 0.015),
        # North Nuclear + Efficient CCGTs
        ("N_Nuclear_Com", 6, 1100.0, 6.4, GEN_TYPE_BASE, 0.012),
        ("N_CCGT_DFWW", 7, 430.0, 24.5, GEN_TYPE_GAS, 0.032),
        ("N_CCGT_DFWN", 8, 390.0, 25.8, GEN_TYPE_GAS, 0.032),
        ("N_CCGT_Dallas", 9, 410.0, 26.7, GEN_TYPE_GAS, 0.035),
        ("N_CCGT_Temple", 10, 370.0, 28.1, GEN_TYPE_GAS, 0.035),
        ("N_CCGT_Waco", 11, 350.0, 29.4, GEN_TYPE_GAS, 0.035),
        ("N_Peaker_DFWW", 7, 240.0, 35.0, GEN_TYPE_GAS, 0.045),
        ("N_Peaker_Dal", 9, 230.0, 37.2, GEN_TYPE_GAS, 0.045),
        # Houston Load Pocket (local gas + high-heat-rate peakers + scarcity CTs)
        ("H_CCGT_Cyp", 12, 220.0, 33.4, GEN_TYPE_GAS, 0.038),
        ("H_CCGT_Katy", 13, 200.0, 36.1, GEN_TYPE_GAS, 0.038),
        ("H_Steam_AI1", 14, 170.0, 41.8, GEN_TYPE_GAS, 0.045),
        ("H_Steam_AI2", 15, 160.0, 47.5, GEN_TYPE_GAS, 0.048),
        ("H_Peaker_Ship", 16, 150.0, 61.0, GEN_TYPE_GAS, 0.055),
        ("H_Peaker_Galv", 17, 130.0, 76.5, GEN_TYPE_GAS, 0.055),
        ("H_CT_AI1", 14, 120.0, 195.0, GEN_TYPE_GAS, 0.065),
        ("H_CT_AI2", 15, 125.0, 365.0, GEN_TYPE_GAS, 0.070),
        # South Coastal Wind + Gas
        ("S_Wind_SA", 18, 250.0, -11.5, GEN_TYPE_WIND, 0.025),
        ("S_Wind_Aus", 19, 230.0, -9.8, GEN_TYPE_WIND, 0.025),
        ("S_CCGT_Cor", 20, 290.0, 27.3, GEN_TYPE_GAS, 0.035),
        ("S_CCGT_Vic", 21, 270.0, 28.9, GEN_TYPE_GAS, 0.035),
        ("S_CCGT_Bay", 22, 230.0, 31.8, GEN_TYPE_GAS, 0.038),
        ("S_Steam_Lar", 23, 190.0, 38.6, GEN_TYPE_GAS, 0.042),
        ("S_Peaker_SA", 18, 170.0, 54.0, GEN_TYPE_GAS, 0.050),
        ("S_CT_Vic", 21, 145.0, 155.0, GEN_TYPE_GAS, 0.060),
    ]

    gen_names = [g[0] for g in gens]
    gen_bus = np.array([g[1] for g in gens], dtype=np.int32)
    gen_cap = np.array([g[2] for g in gens], dtype=np.float64)
    gen_cost = np.array([g[3] for g in gens], dtype=np.float64)
    gen_type = np.array([g[4] for g in gens], dtype=np.int32)
    gen_for = np.array([g[5] for g in gens], dtype=np.float64)

    ptdf, lodf, is_bridge = compute_network_matrices(
        24, from_bus, to_bus, susceptance, fmax
    )

    ftr_paths = [
        {"id": "W_PAN->H_AI2", "name": "West Panhandle -> Houston AI2", "src": 0, "sink": 15},
        {"id": "N_DAL->H_AI2", "name": "North Dallas -> Houston AI2", "src": 9, "sink": 15},
        {"id": "N_TEM->H_AI1", "name": "North Temple -> Houston AI1", "src": 10, "sink": 14},
        {"id": "S_VIC->H_AI2", "name": "South Victoria -> Houston AI2", "src": 21, "sink": 15},
        {"id": "W_MCC->N_DAL", "name": "West McCamey -> North Dallas", "src": 2, "sink": 9},
        {"id": "W_ODE->S_AUS", "name": "West Odessa -> South Austin", "src": 5, "sink": 19},
        {"id": "N_COM->H_SHP", "name": "North Comanche -> Houston Ship", "src": 6, "sink": 16},
        {"id": "S_COR->H_AI1", "name": "South Corpus -> Houston AI1", "src": 20, "sink": 14},
    ]

    return GridSpec(
        n_buses=24,
        n_lines=len(edges),
        n_gens=len(gens),
        bus_names=bus_names,
        bus_zones=bus_zones,
        bus_xy=bus_xy,
        base_demand=base_demand,
        from_bus=from_bus,
        to_bus=to_bus,
        susceptance=susceptance,
        fmax=fmax,
        line_names=line_names,
        line_outage_prob=line_outage_prob,
        gen_names=gen_names,
        gen_bus=gen_bus,
        gen_cap=gen_cap,
        gen_cost=gen_cost,
        gen_type=gen_type,
        gen_for=gen_for,
        ptdf=ptdf,
        lodf=lodf,
        is_bridge=is_bridge,
        ftr_paths=ftr_paths,
    )
