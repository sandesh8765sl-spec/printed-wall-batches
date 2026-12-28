"""How different were our 27 hempcrete batches?

data/hempcrete_cubes.csv holds 239 tested cubes: 3 blends x 9 batches x 3 ages, 3 cubes each
(4 of the 243 cast cubes were damaged and never tested).

The stress is read at 10% strain, because hempcrete has no clear peak. Some hempcrete studies call
such a stress the strength, and divided by the strain it is also a rough stiffness. One factor per
batch is therefore used for both. That is an assumption, and run_study.py tests it.
"""

import csv
import math


def read_cubes(path):
    """Read the cube file into a list of dictionaries."""
    with open(path, newline="", encoding="utf-8") as file:
        return [
            {
                "blend": row["blend"],
                "batch": row["batch"],
                "age": int(row["age_days"]),
                "tested_at": int(row["tested_at_days"]),      # 20 cubes were one day late
                "stress": float(row["stress_MPa"]),
                "density": float(row["density_kg_m3"]),
            }
            for row in csv.DictReader(file)
        ]


def mean(values):
    return sum(values) / len(values)


def batch_factors(cubes, age, column="stress"):
    """Each batch divided by the average of the nine batches of its blend.

    0.69 means 31% below average. Returns {"M1-B06": 0.69, ...}.
    """
    batch_values = {}
    for cube in cubes:
        if cube["age"] == age:
            batch_values.setdefault((cube["blend"], cube["batch"]), []).append(cube[column])
    batch_means = {key: mean(values) for key, values in batch_values.items()}
    factors = {}
    for (blend, batch), value in batch_means.items():
        blend_mean = mean([m for (b, _), m in batch_means.items() if b == blend])
        factors[batch] = value / blend_mean
    return factors


def split_scatter(groups):
    """One-way ANOVA: split scatter into batch-to-batch and cube-to-cube.

    groups = {blend: {batch: [relative cube values]}}.
    Returns the two standard deviations. The idea: batch means scatter for two reasons, real
    differences between batches and plain cube noise. Subtracting the noise leaves the real part.
    """
    within = between = 0.0            # sums of squares
    cubes = batches = 0
    size_term = 0.0
    for blend in groups.values():
        n = sum(len(values) for values in blend.values())
        blend_mean = sum(sum(values) for values in blend.values()) / n
        for values in blend.values():
            batch_mean = mean(values)
            within += sum((v - batch_mean) ** 2 for v in values)
            between += len(values) * (batch_mean - blend_mean) ** 2
        cubes += n
        batches += len(blend)
        size_term += n - sum(len(values) ** 2 for values in blend.values()) / n
    freedom_between = batches - len(groups)                 # 27 - 3 = 24
    cubes_per_batch = size_term / freedom_between           # just under 3: some cubes were damaged
    noise = within / (cubes - batches)                      # mean square within batches
    signal = between / freedom_between                      # mean square between batches
    batch_variance = max(0.0, (signal - noise) / cubes_per_batch)
    return math.sqrt(batch_variance), math.sqrt(noise)


def without_cube_noise(factor, batch_sd, cube_sd, cubes=3):
    """Best guess of a batch's true factor once the luck of testing few cubes is taken out.

    The mean of three cubes still carries cube noise, so an extreme batch looks a bit more extreme
    than it is. Only the real share of the scatter is kept: 0.69 becomes 0.77 at 7 days.
    """
    real_share = batch_sd**2 / (batch_sd**2 + cube_sd**2 / cubes)
    return 1 - real_share * (1 - factor)


def relative_cubes(cubes, age):
    """Group cube stresses by blend and batch, each divided by its blend average."""
    groups = {}
    for cube in cubes:
        if cube["age"] == age:
            blend = groups.setdefault(cube["blend"], {})
            blend.setdefault(cube["batch"], []).append(cube["stress"])
    for blend in groups.values():
        blend_mean = mean([mean(values) for values in blend.values()])
        for batch in blend:
            blend[batch] = [value / blend_mean for value in blend[batch]]
    return groups
