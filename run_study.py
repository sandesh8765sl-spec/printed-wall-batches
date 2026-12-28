"""Run the whole study: python run_study.py

It prints the results used in the README, saves them in results/ and draws the two figures.
"""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import batch_scatter as bs
import wall_model as wm

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
FIGURES = HERE / "figures"

# All walls are 1 m long and get a new layer every 9.6 s, as in the paper. Only the thickness
# changes, so a thicker wall means a wider nozzle and not a second pass.
SECONDS = wm.layer_time(1.0)
WALLS = {40: "thin", 55: "same as the paper", 100: "thick"}     # thickness in mm

BLACK, ORANGE, GREY = "#1A1A1A", "#C44E00", "#9A9A9A"


def save(name, header, rows):
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / name, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


# 1. Does the model match walls that were really printed? -------------------------------------

def check_published_tests():
    print("1. Published wall tests (Suiker et al. 2020)")
    rows = []
    with open(HERE / "data" / "published_tests.csv", newline="", encoding="utf-8") as file:
        for test in csv.DictReader(file):
            seconds = wm.layer_time(float(test["wall_length_m"]))
            if test["fails_by"] == "buckles":
                layers = wm.buckling_layers(0.055, seconds, float(test["stiffness_Pa"]),
                                            float(test["stiffness_curing_per_s"]))
            else:
                layers = wm.crushing_layers(seconds)
            rows.append([test["test"], test["fails_by"], test["material_values"],
                         test["paper_model_layers"], int(np.ceil(layers)), round(layers, 2),
                         test["measured_layers"], test["where_in_paper"]])
            print(f"   {test['test']:32s} {test['fails_by']}  paper's model "
                  f"{test['paper_model_layers']}  this code {int(np.ceil(layers))}  "
                  f"measured {test['measured_layers']}")
    save("1_published_tests.csv",
         ["test", "fails_by", "material_values", "paper_model_layers", "this_code_layers",
          "this_code_not_rounded", "measured_layers", "where_in_paper"], rows)


# 2. How different were our batches? ----------------------------------------------------------

def describe_batches(cubes):
    print("\n2. Hempcrete batches, relative to the average of their blend")
    factors = {age: bs.batch_factors(cubes, age) for age in (7, 21, 56)}
    for age, f in factors.items():
        weakest, strongest = min(f, key=f.get), max(f, key=f.get)
        batch_sd, cube_sd = bs.split_scatter(bs.relative_cubes(cubes, age))
        print(f"   {age:2d} days: weakest {weakest} {f[weakest]:.3f}, strongest {strongest} "
              f"{f[strongest]:.3f}; scatter between batches {100 * batch_sd:.1f}%, "
              f"between cubes of one batch {100 * cube_sd:.1f}%")
    save("2_batch_factors.csv", ["batch", "factor_7_days", "factor_21_days", "factor_56_days"],
         [[b] + [round(factors[age][b], 4) for age in (7, 21, 56)] for b in sorted(factors[7])])
    return factors


# 3. What does each batch do to a printed wall? -----------------------------------------------

def print_walls_with_each_batch(factors):
    print("\n3. Layers at collapse, using the 7-day factor of each batch")
    rows = []
    weakest = min(factors[7], key=factors[7].get)
    strongest = max(factors[7], key=factors[7].get)
    for mm, name in WALLS.items():
        normal, how = wm.collapse(mm / 1000, SECONDS)
        rows.append([mm, "average batch", 1.0, normal, how])
        result = {b: wm.collapse(mm / 1000, SECONDS, f) for b, f in factors[7].items()}
        rows += [[mm, b, round(factors[7][b], 4), *result[b]] for b in sorted(result)]
        lost = normal - result[weakest][0]
        crushed = sum(1 for _, h in result.values() if h == "crushes")
        fine = sum(1 for layers, _ in result.values() if layers >= normal)
        slower = wm.seconds_to_reach(min(wm.heights(mm / 1000, SECONDS)), mm / 1000,
                                     stiffness=factors[7][weakest], strength=factors[7][weakest])
        print(f"   {mm:3d} mm wall ({name}): average batch {normal} ({how}); weakest batch "
              f"{weakest} {result[weakest][0]} ({result[weakest][1]}); lost {lost} layers "
              f"({100 * lost / normal:.1f}%)")
        print(f"          strongest batch {result[strongest][0]}; {fine} of 27 batches reach "
              f"{normal} layers or more; {crushed} of 27 crush")
        print(f"          the weakest batch reaches the same height at {slower:.0f} s per layer "
              f"instead of {SECONDS:.1f} s")
    save("3_walls.csv", ["thickness_mm", "batch", "factor", "layers_at_collapse", "how"], rows)

    # Why the loss differs: the 55 mm wall before rounding up to whole layers
    f = factors[7][weakest]
    average, weak = wm.heights(0.055, SECONDS), wm.heights(0.055, SECONDS, f, f)
    for word, a, w in zip(("buckling", "crushing"), average, weak):
        print(f"   55 mm wall, {word} alone: {a:.2f} -> {w:.2f} layers ({100 * (w / a - 1):.0f}%)")

    # Thickness at which an average batch starts to crush instead of buckle, in steps of 0.1 mm
    switch = next(mm / 10 for mm in range(300, 1500)
                  if wm.collapse(mm / 10000, SECONDS)[1] == "crushes")
    print(f"   an average batch starts to crush instead of buckle at {switch:.0f} mm")


# 4. How sure is the result? ------------------------------------------------------------------

def side_checks(cubes, factors):
    print("\n4. The 55 mm wall again, done in other ways (before rounding up)")
    rows = []
    for age in (7, 21, 56):
        weakest = min(factors[age], key=factors[age].get)
        f = factors[age][weakest]
        no_noise = bs.without_cube_noise(f, *bs.split_scatter(bs.relative_cubes(cubes, age)))
        density = bs.batch_factors(cubes, age, column="density")[weakest]
        cases = {
            "main method":
                dict(stiffness=f, strength=f),
            "correction 1: wall equation solved directly":
                dict(stiffness=f, strength=f, direct=True),
            "correction 2: cube noise taken out":
                dict(stiffness=no_noise, strength=no_noise),
            "both corrections":
                dict(stiffness=no_noise, strength=no_noise, direct=True),
            "what if: the batch keeps its own density":
                dict(stiffness=f, strength=f, density=density),
            "what if: it gains as much per second as the average batch":
                dict(stiffness=f, strength=f, curing=1 / f),
            "what if: it also cures more slowly":
                dict(stiffness=f, strength=f, curing=f),
            "what if: it is less stiff but just as strong":
                dict(stiffness=f),
            # The curing factor also acts on the strength here, but this wall buckles anyway
            "both corrections and the three gentle what-ifs":
                dict(stiffness=no_noise, density=density, curing=1 / no_noise, direct=True),
        }
        for case, concrete in cases.items():
            average = min(wm.heights(0.055, SECONDS, direct=concrete.get("direct", False)))
            buckling, crushing = wm.heights(0.055, SECONDS, **concrete)
            weak = min(buckling, crushing)
            rows.append([age, weakest, case, round(average, 2), round(weak, 2),
                         round(average - weak, 2),
                         "buckles" if buckling < crushing else "crushes",
                         wm.seconds_to_reach(average, 0.055, **concrete)])
        print(f"   {age}-day cubes: weakest batch {weakest} {f:.3f}, "
              f"with the cube noise taken out {no_noise:.3f}")
    print("\n   7-day cubes                                               average  weakest   lost")
    for _, _, case, average, weak, lost, how, seconds in rows[:9]:
        print(f"   {case:57s} {average:5.2f}    {weak:5.2f}   {lost:5.2f}  {how}, "
              f"{seconds:.0f} s per layer to reach the same height")
    both = [row[5] for row in rows if row[2] == "both corrections"]
    single = [row[5] for row in rows if row[2].startswith("what if")]
    together = [row[5] for row in rows if row[2].startswith("both corrections and")]
    print(f"   both corrections with 7, 21 and 56-day cubes: {both} layers lost")
    print(f"   one what-if at a time, all cube ages: {min(single)} to {max(single)} layers lost")
    print(f"   corrections and gentle what-ifs together, all ages: {min(together)} to "
          f"{max(together)} layers lost")
    save("4_side_checks.csv", ["cube_age_days", "weakest_batch", "case", "average_batch_layers",
                               "weakest_batch_layers", "layers_lost", "weakest_batch_falls_by",
                               "seconds_per_layer_to_reach_same_height"], rows)


# 5. Is the buckling formula right? -----------------------------------------------------------

def compare_buckling():
    print("\n5. Buckling of the 55 mm wall, found in three ways (before rounding up)")
    with open(HERE / "abaqus" / "abaqus_check.csv", newline="", encoding="utf-8") as file:
        abaqus = {row["batch"]: row for row in csv.DictReader(file)
                  if row["layers_at_load_factor_1"]}
    batches = [float(abaqus[name]["factor"]) for name in ("average", "weakest")]
    rows = [
        ["paper's formula (Eq. 9)"] + [wm.heights(0.055, SECONDS, f)[0] for f in batches],
        ["same equation solved directly"] + [wm.heights(0.055, SECONDS, f, direct=True)[0]
                                             for f in batches],
        ["Abaqus solid elements"] + [float(abaqus[name]["layers_at_load_factor_1"])
                                     for name in ("average", "weakest")],
    ]
    for name, average, weak in rows:
        print(f"   {name:30s} average batch {average:.2f}, weakest batch {weak:.2f}, "
              f"lost {average - weak:.2f}")
    save("5_buckling_three_ways.csv", ["method", "average_batch", "weakest_batch", "lost"],
         [[name, round(a, 2), round(w, 2), round(a - w, 2)] for name, a, w in rows])

    # Hand check: could the wall really stand as high as the formula says?
    formula, direct = rows[0][1], rows[1][1]
    stiffer = 1 + wm.STIFFNESS_CURING * formula * SECONDS       # oldest layer at that moment
    limit = wm.buckling_layers(0.055, SECONDS, stiffer * wm.STIFFNESS, curing=0)
    print(f"   the formula is {100 * (formula / direct - 1):.1f}% above the direct solution")
    print(f"   hand check: at {formula:.2f} layers the oldest layer is {100 * (stiffer - 1):.0f}% "
          f"stiffer than fresh; if every layer were that stiff, the limit would be {limit:.2f}")


# Figures -------------------------------------------------------------------------------------

def figure_style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 11,
        "axes.labelsize": 11, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
        "legend.frameon": False,
    })


def figure_batches(cubes, factors):
    """Every 7-day cube and the mean of its batch, relative to the blend average."""
    figure, axes = plt.subplots(figsize=(6.5, 4.0), layout="constrained")
    groups = bs.relative_cubes(cubes, 7)
    weakest = min(factors[7], key=factors[7].get)
    ticks, names, x = [], [], 0
    for blend, label in (("M1", "coarse 70:30"), ("M2", "50:50"), ("M3", "fine 30:70")):
        start = x
        for batch in sorted(groups[blend]):
            values = groups[blend][batch]
            color = ORANGE if batch == weakest else BLACK
            axes.plot([x - 0.12, x, x + 0.12][:len(values)], values, "o", ms=4, color=color,
                      mfc="white", mew=1.0)
            axes.plot([x - 0.32, x + 0.32], [factors[7][batch]] * 2, color=color, lw=2.6,
                      solid_capstyle="butt")
            ticks.append(x)
            names.append(str(int(batch[-2:])))
            if batch == weakest:
                axes.annotate(f"weakest batch\n{100 * (1 - factors[7][batch]):.0f}% below average",
                              (x + 0.36, factors[7][batch]), (x + 1.0, 0.565), color=color,
                              va="center", arrowprops=dict(arrowstyle="-", color=color, lw=0.8))
            x += 1
        axes.plot([start - 0.5, x - 0.5], [1, 1], color=GREY, lw=1.0, zorder=0)
        axes.text((start + x - 1) / 2, 1.44, label, ha="center", va="bottom")
        x += 1.2
    axes.set_xticks(ticks, names)
    axes.set_xlabel("Batch (casting day), three hemp blends")
    axes.set_ylabel("Stress at 10% strain / blend average")
    axes.set_ylim(0.45, 1.55)
    axes.set_title("27 hempcrete batches at 7 days, each compared with its own blend")
    axes.plot([], [], "o", ms=4, color=BLACK, mfc="white", mew=1.0, label="one cube")
    axes.plot([], [], color=BLACK, lw=2.6, label="batch mean")
    axes.plot([], [], color=GREY, lw=1.0, label="blend average")
    figure.legend(*axes.get_legend_handles_labels(), loc="outside lower center", ncols=3)
    return figure


def figure_walls(factors):
    """Layers at collapse against wall thickness, one line per batch."""
    figure, axes = plt.subplots(figsize=(6.5, 4.4), layout="constrained")
    mm = np.linspace(30, 110, 641)

    def height(t, factor):
        return min(wm.heights(t / 1000, SECONDS, stiffness=factor, strength=factor))

    def line(factor):
        return [height(t, factor) for t in mm]

    weakest = min(factors[7], key=factors[7].get)
    for batch, factor in factors[7].items():
        if batch != weakest:
            axes.plot(mm, line(factor), color=GREY, lw=0.8, alpha=0.75, zorder=1)
    normal, weak = line(1.0), line(factors[7][weakest])
    axes.plot(mm, normal, color=BLACK, lw=2.6, zorder=3)
    axes.plot(mm, weak, color=ORANGE, lw=2.6, zorder=3)
    axes.text(111, normal[-1], "average\nbatch", color=BLACK, va="center")
    axes.text(111, weak[-1], "weakest\nof our 27", color=ORANGE, va="center")
    axes.text(111, 25.6, "other\nbatches", color="#6B6B6B", va="center")
    for t in WALLS:
        top = wm.collapse(t / 1000, SECONDS)[0]
        low = wm.collapse(t / 1000, SECONDS, factors[7][weakest])[0]
        axes.plot([t, t], [height(t, factors[7][weakest]), 30], color="#D0D0D0", lw=0.9, zorder=0)
        axes.text(t, 30.6, f"{t} mm:\n{top} → {low}", ha="center", va="bottom")
    axes.annotate("sloping part: the wall buckles", (34, 12.0), (31, 7.6), va="center",
                  arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.8))
    axes.annotate("flat part: the bottom layers crush", (75, 12.8), (71, 7.6), va="center",
                  arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.8))
    axes.set_xlim(30, 110)
    axes.set_ylim(0, 34.5)
    axes.set_yticks(range(0, 31, 5))
    axes.set_xlabel("Wall thickness (mm)")
    axes.set_ylabel("Layers when the wall falls\n(lines are not rounded)")
    axes.set_title("Whole layers at collapse, average batch → weakest batch")
    return figure


def main():
    cubes = bs.read_cubes(HERE / "data" / "hempcrete_cubes.csv")
    check_published_tests()
    factors = describe_batches(cubes)
    print_walls_with_each_batch(factors)
    side_checks(cubes, factors)
    compare_buckling()
    figure_style()
    FIGURES.mkdir(exist_ok=True)
    figure_batches(cubes, factors).savefig(FIGURES / "batches.png", dpi=200)
    figure_walls(factors).savefig(FIGURES / "walls.png", dpi=200)
    print("\nSaved the tables in results/ and the figures in figures/")


if __name__ == "__main__":
    main()
