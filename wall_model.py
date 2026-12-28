"""How many layers can a freshly printed wall take before it falls?

While it is being printed, a free-standing wall can fall in two ways:

    it BUCKLES  - it is too slender for its stiffness and leans over
    it CRUSHES  - the weight on the lowest layers reaches their strength

It falls in whichever way comes first.

Both formulas come from Suiker, Wolfs, Lucas and Salet (2020), "Elastic buckling and
plastic collapse during 3D concrete printing", Cement and Concrete Research 135, 106016.
The equation and table numbers in this file are from that paper.
Units are SI everywhere: metres, seconds, pascals, kilograms.
"""

import math

GRAVITY = 9.81              # m/s2

# Printer settings (Table 2)
LAYER = 0.0095              # m, height of one printed layer
NOZZLE_SPEED = 6.250 / 60   # m/s (6250 mm per minute)
DENSITY = 2100.0            # kg/m3

# Fresh concrete, measured by the authors in separate tests (Table 3)
STIFFNESS = 48564.0         # Pa, as it leaves the nozzle
STIFFNESS_CURING = 8.954e-4  # per second, stiffness gained as a share of the start value
STRENGTH = 2835.0           # Pa, as it leaves the nozzle
STRENGTH_CURING = 1.934e-3  # per second, strength gained as a share of the start value
POISSON = 0.3


def layer_time(wall_length):
    """Seconds needed to print one layer of a straight wall."""
    return wall_length / NOZZLE_SPEED


def buckling_layers(thickness, seconds, stiffness=STIFFNESS, curing=STIFFNESS_CURING,
                    density=DENSITY):
    """Layers at which a free-standing wall buckles under its own weight (not rounded)."""
    growth = LAYER / seconds                                          # m/s, Eq. 2
    bending = stiffness * thickness**3 / (12 * (1 - POISSON**2))      # N m, Eq. 6
    size = (bending / (density * GRAVITY * thickness)) ** (1 / 3)     # m, from Eq. 5
    curing_number = size * curing / growth                            # Eq. 5
    height = size * (1.98635 + 0.996 * curing_number**0.793)          # m, Eq. 9
    return height / LAYER


def buckling_layers_direct(thickness, seconds, stiffness=STIFFNESS, curing=STIFFNESS_CURING,
                           density=DENSITY):
    """The same buckling height, solved directly instead of with Eq. 9 (not rounded).

    Eq. 9 is an approximation of the wall's bending equation. This solves that equation in small
    steps. Start at the free top of a slightly tilted wall and walk down: the weight above, acting
    on the tilt, adds to the bending moment, and the moment turns the wall back. The base plate
    allows no tilt, so the wall buckles at the height where the tilt first returns to zero.
    """
    growth = LAYER / seconds
    bending = stiffness * thickness**3 / (12 * (1 - POISSON**2))
    step = LAYER / 200
    depth, tilt, moment = 0.0, 1.0, 0.0
    while True:
        weight_above = density * GRAVITY * thickness * depth
        age = depth / growth                    # the deeper a layer lies, the older it is
        moment += weight_above * tilt * step
        turn = moment / (bending * (1 + curing * age)) * step
        if turn >= tilt:                        # the tilt reaches zero within this step
            return (depth + step * tilt / turn) / LAYER
        tilt -= turn
        depth += step


def crushing_layers(seconds, strength=STRENGTH, curing=STRENGTH_CURING, density=DENSITY):
    """Layers at which the lowest free layer is crushed by the weight above (not rounded)."""
    growth = LAYER / seconds                                          # m/s, Eq. 2
    height_if_no_curing = strength / (density * GRAVITY)              # m, from Eq. 13
    curing_number = height_if_no_curing * curing / growth             # Eq. 13
    if curing_number >= 1:
        return math.inf        # strength grows faster than the weight: it never crushes
    height = height_if_no_curing / (1 - curing_number)                # m, Eq. 12
    # The base plate holds the bottom layer, so the second layer is the one that fails.
    # The paper adds one layer for this (Section 2.2).
    return height / LAYER + 1


def heights(thickness, seconds, stiffness=1.0, strength=1.0, curing=1.0, density=1.0,
            direct=False):
    """Return the buckling and the crushing height of a wall, in layers (not rounded).

    Stiffness, strength, curing and density are factors: 1.0 is the concrete of the paper, 0.69 is
    31% less. direct=True solves the wall equation directly instead of using Eq. 9.
    """
    buckling_height = buckling_layers_direct if direct else buckling_layers
    buckling = buckling_height(thickness, seconds, stiffness * STIFFNESS,
                               curing * STIFFNESS_CURING, density * DENSITY)
    crushing = crushing_layers(seconds, strength * STRENGTH, curing * STRENGTH_CURING,
                               density * DENSITY)
    return buckling, crushing


def collapse(thickness, seconds, batch=1.0):
    """Return (layers at collapse, "buckles" or "crushes") for a wall made from one batch.

    batch = 1.0 is an average batch. batch = 0.69 is 31% less stiff and strong at every age.
    The lower of the two heights decides. It is rounded up to whole layers, as in the paper.
    """
    buckling, crushing = heights(thickness, seconds, stiffness=batch, strength=batch)
    if buckling < crushing:
        return math.ceil(buckling), "buckles"
    return math.ceil(crushing), "crushes"


def seconds_to_reach(height, thickness, **concrete):
    """Time per layer (s) at which this concrete reaches a given height (in layers, not rounded).

    Printing slower gives the lower layers more time to harden. The printer is slowed down in
    steps of 0.1 s, starting from the paper's 9.6 s, until the wall is high enough.
    """
    seconds = layer_time(1.0)
    while min(heights(thickness, seconds, **concrete)) < height:
        seconds += 0.1
    return round(seconds, 1)
