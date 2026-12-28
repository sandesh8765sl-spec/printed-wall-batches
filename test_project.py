"""Quick checks. Run with: pytest"""

import csv
import math
from pathlib import Path

import pytest

import batch_scatter as bs
import wall_model as wm

HERE = Path(__file__).resolve().parent
CUBES = bs.read_cubes(HERE / "data" / "hempcrete_cubes.csv")
OTHER_DAY = dict(stiffness=55000.0, curing=7.0e-3)      # Table 10 of the paper


@pytest.mark.parametrize("wall_length, material, paper_layers, measured", [
    (1.0, {}, 20, 21),
    (1.0, OTHER_DAY, 26, 23),
    (2.5, OTHER_DAY, 33, 32),
    (5.0, OTHER_DAY, 43, 46),
])
def test_buckling_matches_the_paper(wall_length, material, paper_layers, measured):
    layers = math.ceil(wm.buckling_layers(0.055, wm.layer_time(wall_length), **material))
    assert layers == paper_layers                    # same number as the paper's own model
    assert abs(layers - measured) <= 3               # and close to the printed wall


def test_crushing_matches_the_paper():
    assert math.ceil(wm.crushing_layers(wm.layer_time(1.0))) == 21


def test_table_4_values():
    # Wall growth 0.990 mm/s and a layer every 9.6 s
    assert wm.layer_time(1.0) == pytest.approx(9.6)
    assert 1000 * wm.LAYER / wm.layer_time(1.0) == pytest.approx(0.990, abs=0.001)


def test_buckling_follows_the_cube_root():
    # Without curing, 8 times the stiffness gives exactly 2 times the height
    normal = wm.buckling_layers(0.055, 9.6, stiffness=1000, curing=0)
    stiff = wm.buckling_layers(0.055, 9.6, stiffness=8000, curing=0)
    assert stiff / normal == pytest.approx(2.0)


def test_crushing_follows_strength_directly():
    # Without curing, 2 times the strength gives 2 times the height (above the held layer)
    normal = wm.crushing_layers(9.6, strength=1000, curing=0) - 1
    strong = wm.crushing_layers(9.6, strength=2000, curing=0) - 1
    assert strong / normal == pytest.approx(2.0)


def test_direct_solution_agrees_with_the_formula_without_curing():
    # 1.98635 is then the exact classical value for a wall under its own weight
    formula = wm.buckling_layers(0.055, 9.6, curing=0)
    assert wm.buckling_layers_direct(0.055, 9.6, curing=0) == pytest.approx(formula, rel=1e-4)


def test_formula_reads_a_little_high_with_curing():
    formula = wm.buckling_layers(0.055, 9.6)
    direct = wm.buckling_layers_direct(0.055, 9.6)
    assert 1.02 < formula / direct < 1.03
    # Hand check: give every layer the stiffness of the oldest one. The real wall must be lower.
    oldest = 1 + wm.STIFFNESS_CURING * formula * 9.6
    limit = wm.buckling_layers(0.055, 9.6, stiffness=oldest * wm.STIFFNESS, curing=0)
    assert direct < limit < formula


def test_abaqus_agrees_with_the_direct_solution():
    with open(HERE / "abaqus" / "abaqus_check.csv", newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["layers_at_load_factor_1"]]
    assert len(rows) == 2
    for row in rows:
        direct = wm.heights(0.055, 9.6, stiffness=float(row["factor"]), direct=True)[0]
        assert float(row["layers_at_load_factor_1"]) == pytest.approx(direct, rel=0.02)


def test_same_gain_in_pascals_per_second():
    # Half the start value with twice the curing rate gains as many pascals per second. Then only
    # the start value counts: half the strength gives half the height above the held layer.
    normal = wm.heights(0.055, 9.6)[1] - 1
    weak = wm.heights(0.055, 9.6, strength=0.5, curing=2.0)[1] - 1
    assert weak / normal == pytest.approx(0.5)


def test_slow_printing_never_crushes():
    # Strength then grows faster than the weight above it
    assert wm.crushing_layers(3600) == math.inf
    assert wm.collapse(0.100, 3600)[1] == "buckles"


def test_printing_slower_helps_a_weak_batch():
    normal = min(wm.heights(0.055, 9.6))
    weak = dict(stiffness=0.7, strength=0.7)
    seconds = wm.seconds_to_reach(normal, 0.055, **weak)
    assert seconds > 9.6
    assert min(wm.heights(0.055, seconds, **weak)) >= normal
    assert min(wm.heights(0.055, seconds - 0.2, **weak)) < normal


def test_recovery_time_is_set_by_buckling():
    # At the slow speed crushing is far away, so the lower strength no longer matters
    normal = min(wm.heights(0.055, 9.6))
    weaker = wm.seconds_to_reach(normal, 0.055, stiffness=0.69, strength=0.69)
    less_stiff = wm.seconds_to_reach(normal, 0.055, stiffness=0.69)
    assert weaker == less_stiff
    buckling, crushing = wm.heights(0.055, weaker, stiffness=0.69, strength=0.69)
    assert crushing > 2 * buckling


def test_all_cubes_are_there():
    assert len(CUBES) == 239
    assert len({cube["batch"] for cube in CUBES}) == 27
    late = [cube for cube in CUBES if cube["tested_at"] != cube["age"]]
    assert len(late) == 20
    assert not {"M1-B06", "M3-B01", "M1-B02"} & {cube["batch"] for cube in late}


def test_batch_factors_average_to_one():
    factors = bs.batch_factors(CUBES, 7)
    for blend in ("M1", "M2", "M3"):
        values = [f for batch, f in factors.items() if batch.startswith(blend)]
        assert len(values) == 9
        assert sum(values) / 9 == pytest.approx(1.0)


def test_scatter_on_a_hand_calculated_example():
    # Two batches of two cubes. Batch means 1.0 and 2.0; every cube is 0.1 from its mean.
    # Within: 4 x 0.01 / 2 = 0.02. Between: 2 x (0.25 + 0.25) / 1 = 1.0.
    # Batch variance = (1.0 - 0.02) / 2 = 0.49, so the batch scatter is 0.7.
    groups = {"blend": {"a": [0.9, 1.1], "b": [1.9, 2.1]}}
    batch_sd, cube_sd = bs.split_scatter(groups)
    assert batch_sd == pytest.approx(0.7)
    assert cube_sd == pytest.approx(math.sqrt(0.02))


def test_taking_out_cube_noise():
    # Three cubes with a scatter of 0.1 x sqrt(3) leave a noise of 0.1 in the batch mean. With a
    # real batch scatter of 0.1 as well, half of the gap is real: 0.7 becomes 0.85.
    assert bs.without_cube_noise(0.7, 0.1, 0.1 * math.sqrt(3)) == pytest.approx(0.85)
