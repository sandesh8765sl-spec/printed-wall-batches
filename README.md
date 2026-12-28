# What does a weak batch do to a printed wall?

A wall printed from fresh concrete can fall while it is still being printed. This small study asks how much sooner it falls when the batch is a weak one.

The wall model and the printing concrete come from a published paper ([Suiker et al. 2020](https://doi.org/10.1016/j.cemconres.2020.106016)). Only the scatter between batches is ours: it was measured on 27 batches of hempcrete that Sachin Lamichhane and I cast and tested. Nothing was printed for this study.

![Layers at collapse against wall thickness, one line for each of the 27 batches](figures/walls.png)

| Wall, 1 m long | Average batch | Weakest of our 27 batches | Lost | Time per layer the weak batch needs to reach the same height |
|---|---|---|---|---|
| 40 mm thick | 16 layers, buckles | 14 layers, crushes (buckling is almost as close) | 2 (12.5%) | 53 s instead of 9.6 s |
| 55 mm thick, as in the paper | 20 layers, buckles | 14 layers, crushes | 6 (30%) | 46 s instead of 9.6 s |
| 100 mm thick | 21 layers, crushes | 14 layers, crushes | 7 (33%) | 26 s instead of 9.6 s |

These numbers use the paper's formulas and the batches as measured. After two corrections the 55 mm wall loses about 4 layers instead of 6 (see [How sure is the result?](#how-sure-is-the-result)).

## What I take from this

1. **In a thin wall, a weak batch hurts more than a strong one helps.** In the paper's 55 mm wall the strongest batch adds one layer and the weakest takes away six. 20 of the 27 batches still reach 20 layers. The other 7 crush at the bottom before the wall can buckle. This wall sits close to the switch: from 61 mm on, even an average batch crushes.
2. **A weak batch can cost as much as a crooked wall, or more.** In the paper, walls with layers shifted sideways by 5.5 mm (a tenth of the thickness) fell at 18 and 20 layers instead of 21. That is 1 to 3 layers, measured. In this model the weakest batch costs 6 layers, or about 4 after the corrections.
3. **The batch could help decide the printing speed.** Printing slower gives the lower layers time to harden. With the weakest batch the 55 mm wall could still reach its normal height, but only at about a quarter of the normal speed (36 s per layer after the two corrections, 46 s without them). Slower printing can also weaken the bond between layers, and this model leaves that out.

## How the model works

A fresh wall can fall in two ways, and it falls in whichever comes first.

- **It buckles.** The wall is too slender for its stiffness and leans over. The height follows the cube root of the stiffness, so a batch that is 31% weaker loses only 12%.
- **It crushes.** The weight on the lowest layers reaches their strength. The height follows the strength directly, and a wall that falls sooner has also had less time to harden. The same batch loses 37%.

The concrete gets stiffer and stronger every second, so slower printing helps in both cases. The formulas and the material values are in [`wall_model.py`](wall_model.py), each with its equation or table number in the paper.

A batch that is 31% weaker than average is taken as 31% less stiff and strong at every age. Everything else stays the same. All my walls are 1 m long and get a new 9.5 mm layer every 9.6 s, so a thicker wall means a wider nozzle, not a second pass.

## Does the model match walls that were really printed?

Fairly well. In the first two rows, which are the fair tests, the model is 1 layer low for buckling and 2 layers low for crushing.

| Test in the paper | Falls by | Paper's model | This code | Measured |
|---|---|---:|---:|---:|
| Free wall 1 m | buckling | 20 | 20 | 21 and 21 |
| Small square 4 x 0.25 m | crushing | 21 | 21 | 23 and 23 |
| Free wall 1 m, another day | buckling | 26 | 26 | 23 |
| Free wall 2.5 m, another day | buckling | 33 | 33 | 32 |
| Free wall 5 m, another day | buckling | 43 | 43 | 46 |

The first two are fair because their material values were measured in separate tests. For the other day the authors fitted the stiffness to these same three walls, so those rows only show that my code repeats their model correctly.

## How different were the batches?

![Stress at 10% strain of every 7-day cube, relative to its blend average](figures/batches.png)

There are three blends with nine batches each, and 239 tested cubes. Each batch is compared with the average of its own blend, so differences between blends do not count.

At 7 days the scatter between batches is 12%, and the scatter between cubes of one batch is 13% (one-way ANOVA). The weakest batch was 31% below average at 7 days, 30% at 21 days and 29% at 56 days. It was a different batch each time, but all three were below average at every age. Twenty cubes were tested one day late, none of them from these three batches.

Hempcrete has no clear peak load, so the stress was read at a fixed strain of 10%. Some studies call such a stress the strength, and divided by the strain it is also a rough stiffness. So I use one factor per batch for both. **That is an assumption, and it matters:** a batch that is only less stiff would buckle at 17 layers instead of crushing at 14.

## How sure is the result?

The 55 mm wall again, before rounding up to whole layers:

| | Average batch | Weakest batch | Lost |
|---|---:|---:|---:|
| Main method | 19.35 | 13.21 | 6.14 |
| Correction 1: wall equation solved directly, without the paper's formula | 18.88 | 13.21 | 5.67 |
| Correction 2: luck of testing only three cubes taken out (31% below average becomes 23%) | 19.35 | 15.05 | 4.30 |
| **Both corrections, my best estimate** | **18.88** | **15.05** | **3.83** |
| What if the batch keeps its own density? | 19.35 | 13.65 | 5.70 |
| What if it gains as much per second as the average batch? | 19.35 | 14.61 | 4.74 |
| What if it also cures more slowly (31% lower rate)? | 19.35 | 12.40 | 6.95 |
| What if it is less stiff but just as strong? | 19.35 | 16.97 | 2.38 |

This table uses the 7-day cubes. With the 21-day and 56-day cubes, both corrections give 4.48 and 4.31. If both corrections and the three gentle what-ifs (density, gain, strength) all hold together, only 1.09 to 1.54 layers are lost. So the size of the loss depends on these assumptions.

The time per layer needed to win the height back is in [`4_side_checks.csv`](results/4_side_checks.csv). It is the same whether the batch is weaker or only less stiff. At that slow speed the concrete hardens enough not to crush, so buckling decides, and buckling depends only on stiffness.

**The paper's buckling formula reads a little high here.** The paper calls it an accurate approximation of its wall equation. At this slow curing it is 2.5% too high. A hand check shows the gap: at 19.35 layers the oldest layer is 17% stiffer than fresh concrete, and even if every layer were that stiff, the wall would buckle at 19.09. Solving the equation directly gives 18.88. The authors' own computed curve for a crooked wall, which must approach the same limit, levels off at 2.07 in their units (their Fig. 13). My direct solution gives 2.07 as well, and the formula gives 2.12.

The wall is also rebuilt in Abaqus as a 2D slice, with solid elements and a separate stiffness for every layer. This checks buckling only, because the weakest wall crushes before it gets that high:

| Buckling of the 55 mm wall | Average batch | Weakest batch | Lost |
|---|---:|---:|---:|
| Paper's formula | 19.35 | 16.97 | 2.38 |
| Same equation, solved directly | 18.88 | 16.58 | 2.30 |
| Abaqus, solid elements | 18.63 | 16.29 | 2.34 |

Abaqus is another 0.3 layers lower, because solid elements can also shear and squash. The loss is nearly the same in all three, as the cube root says it should be.

<img src="abaqus/buckled_wall.png" alt="Buckled shape of the 55 mm wall in Abaqus" width="130">

*Buckled shape in Abaqus. The sideways movement is exaggerated.*

## What this does not show

- **The scatter is borrowed.** It was measured on hardened hempcrete, 7 days old or more, not on fresh printing concrete in its first minutes. Hand-tamped hempcrete may also scatter more than a ready-made printing mix. So this is a "what if" study. One hint that the day matters in real printing: the authors printed the same 1 m wall on two different days, and it fell at 21 layers on one day and at 23 on the other.
- **Real batches may also cure at a different rate.** To match the walls of the other day, the authors needed a curing rate almost eight times as high.
- **The start values are not measured directly.** The paper's material tests begin at 5 minutes, but the 1 m walls are finished in about 3 minutes. The values at the nozzle come from a straight line fitted to later tests.
- **The paper printed only 55 mm walls.** The 40 mm and 100 mm walls exist only in the model. All walls here are straight, free-standing and printed from a single batch.
- **The model is not mine.** The formulas are from the paper, and others have put the scatter of fresh concrete into models of these two failures before ([Diab et al. 2023](https://doi.org/10.1617/s11527-023-02167-z)). What I add is scatter measured on our own batches, and the check of the buckling formula.

The next step would be to print the same wall from several batches, test each fresh batch first, and see whether the height at collapse follows the batch.

## Run it

```bash
pip install -r requirements.txt
python run_study.py      # prints the results above, writes results/ and figures/
pytest                   # 19 quick checks
```

| File | What it does |
|---|---|
| `wall_model.py` | the two collapse formulas and the direct buckling solution |
| `batch_scatter.py` | how much the batches differ |
| `run_study.py` | every table and both charts on this page |
| `test_project.py` | checks against the paper and hand calculations |
| `abaqus/buckling_check.py` | the Abaqus/CAE script (the free Learning Edition is enough) |
| `data/` | the cube results and the published wall tests |

## Data and credits

The cube results are from a study by Sachin Lamichhane and me (paper in preparation). Please ask before reusing them.

**References**

- A.S.J. Suiker, R.J.M. Wolfs, S.M. Lucas, T.A.M. Salet (2020). Elastic buckling and plastic collapse during 3D concrete printing. *Cement and Concrete Research* 135, 106016. https://doi.org/10.1016/j.cemconres.2020.106016 (open access, CC BY 4.0)
- Z. Diab, D.P. Do, S. Rémond, D. Hoxha (2023). Probabilistic prediction of structural failure during 3D concrete printing processes. *Materials and Structures* 56, 73. https://doi.org/10.1617/s11527-023-02167-z
