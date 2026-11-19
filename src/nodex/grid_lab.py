"""Change one transmission line on a synthetic grid and recalculate the congestion spread."""

from nodex.network import build_ercot_24bus
from nodex.sced_solver import solve_sced_fast


def main():
    grid = build_ercot_24bus()
    demand = grid.base_demand * 1.22
    print("Synthetic grid • identical demand and offers in both cases")
    for outage in (-1, 33):
        result = solve_sced_fast(
            grid, demand, grid.gen_cap, grid.gen_cost, outage_line=outage
        )
        label = (
            "All lines in service"
            if outage < 0
            else f"Outage of {grid.line_names[outage]}"
        )
        spread = result.lmp[15] - result.lmp[0]
        print(
            f"{label}: {grid.bus_names[0]} ${result.lmp[0]:.2f}/MWh, "
            f"{grid.bus_names[15]} ${result.lmp[15]:.2f}/MWh, spread ${spread:.2f}/MWh"
        )


if __name__ == "__main__":
    main()
