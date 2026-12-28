"""Abaqus check of the buckling formula (the free Learning Edition is enough).

How to run: open Abaqus/CAE, choose File > Set Work Directory (any empty folder), then
File > Run Script... and pick this file.

The wall is drawn from the side: plane strain, solid elements, SI units. Every printed layer has
its own stiffness, because the lower layers are older and have cured for longer. The only load is
the wall's own weight.

Abaqus answers with a load factor: how many times its own weight the wall could carry before it
buckles. A factor of 1 means it buckles now. The script adds one layer at a time and finds where
the factor drops through 1.
"""

from abaqus import *
from abaqusConstants import *
from caeModules import *
import csv

# Same numbers as in wall_model.py
GRAVITY = 9.81
LAYER = 0.0095               # m
SECONDS = 9.6                # s per layer
DENSITY = 2100.0             # kg/m3
STIFFNESS = 48564.0          # Pa
STIFFNESS_CURING = 8.954e-4  # per second
POISSON = 0.3

THICKNESS = 0.055            # m, the paper's wall
BATCHES = [('average', 1.0), ('weakest', 0.6869)]


def load_factor(layers, batch, name):
    """Build a wall with this many layers and return its buckling load factor."""
    model = mdb.Model(name=name)
    height = layers * LAYER

    # One rectangle, cut into its printed layers
    outline = model.ConstrainedSketch(name='outline', sheetSize=1.0)
    outline.rectangle(point1=(0.0, 0.0), point2=(THICKNESS, height))
    wall = model.Part(name='Wall', dimensionality=TWO_D_PLANAR, type=DEFORMABLE_BODY)
    wall.BaseShell(sketch=outline)
    cuts = model.ConstrainedSketch(name='cuts', sheetSize=1.0)
    for i in range(1, layers):
        cuts.Line(point1=(0.0, i * LAYER), point2=(THICKNESS, i * LAYER))
    wall.PartitionFaceBySketch(faces=wall.faces, sketch=cuts)

    # Each layer gets the stiffness for its age. Layer 0 is the bottom one and the oldest.
    for i in range(layers):
        age = (layers - i - 0.5) * SECONDS
        layer = 'Layer-%02d' % (i + 1)
        material = model.Material(name=layer)
        material.Elastic(table=((batch * STIFFNESS * (1 + STIFFNESS_CURING * age), POISSON),))
        material.Density(table=((DENSITY,),))
        model.HomogeneousSolidSection(name=layer, material=layer, thickness=1.0)
        face = wall.faces.findAt(((THICKNESS / 2, (i + 0.5) * LAYER, 0.0),))
        wall.SectionAssignment(region=(face,), sectionName=layer)

    # Four quadratic elements through the thickness, one per layer in height
    wall.setElementType(regions=(wall.faces,),
                        elemTypes=(mesh.ElemType(elemCode=CPE8R, elemLibrary=STANDARD),))
    wall.setMeshControls(regions=wall.faces, elemShape=QUAD, technique=STRUCTURED)
    wall.seedPart(size=THICKNESS / 4)
    wall.generateMesh()

    # Fixed base, own weight, buckling step
    instance = model.rootAssembly.Instance(name='Wall-1', part=wall, dependent=ON)
    base = instance.edges.findAt(((THICKNESS / 2, 0.0, 0.0),))
    model.EncastreBC(name='Base', createStepName='Initial', region=(base,))
    model.BuckleStep(name='Buckle', previous='Initial', numEigen=2, vectors=8,
                     maxIterations=300)
    model.Gravity(name='Own weight', createStepName='Buckle', comp2=-GRAVITY)

    job = mdb.Job(name=name, model=name)
    job.submit(consistencyChecking=OFF)
    job.waitForCompletion()

    # The result file describes each mode as "Mode 1: EigenValue = 1.234"
    odb = session.openOdb(name=name + '.odb')
    factors = [float(frame.description.split('=')[1])
               for frame in odb.steps['Buckle'].frames if 'EigenValue' in frame.description]
    return min(f for f in factors if f > 0), len(wall.nodes)


rows = []
for label, batch in BATCHES:
    layers = 14
    previous = None
    while True:
        factor, nodes = load_factor(layers, batch, 'wall-%s-%d' % (label, layers))
        rows.append([label, batch, layers, nodes, round(factor, 4), ''])
        print('%s batch, %d layers: load factor %.4f' % (label, layers, factor))
        if factor < 1:
            break
        previous = factor
        layers += 1
    # Straight line between the last wall that stood and the first one that buckled
    at_one = layers - 1 + (previous - 1) / (previous - factor)
    rows[-1][-1] = round(at_one, 2)
    print('%s batch: load factor reaches 1 at %.2f layers' % (label, at_one))

with open('abaqus_check.csv', 'w', newline='') as output:
    writer = csv.writer(output)
    writer.writerow(['batch', 'factor', 'layers', 'nodes', 'load_factor', 'layers_at_load_factor_1'])
    writer.writerows(rows)

# Picture of the buckled wall: the average batch, first height with a load factor below 1
first = [r for r in rows if r[0] == 'average'][-1]
view = session.viewports[session.currentViewportName]
view.setValues(displayedObject=session.odbs['wall-average-%d.odb' % first[2]])
view.odbDisplay.display.setValues(plotState=(DEFORMED,))
view.odbDisplay.setFrame(step='Buckle', frame=1)
view.viewportAnnotationOptions.setValues(triad=OFF, title=OFF, state=OFF, legend=OFF,
                                         compass=OFF)
view.view.fitView()
session.printOptions.setValues(vpDecorations=OFF)
session.pngOptions.setValues(imageSize=(1000, 1000))
session.printToFile(fileName='buckled_wall', format=PNG, canvasObjects=(view,))
print('Saved abaqus_check.csv and buckled_wall.png in the work directory')
