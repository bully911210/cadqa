"""Known-good and deliberately defective models with known dimensions."""
import os
import numpy as np
import trimesh

FIX = os.path.join(os.path.dirname(__file__), "_fixtures")
os.makedirs(FIX, exist_ok=True)

BRACKET = '''
import cadquery as cq
PARAMS = {"length": 80.0, "width": 30.0, "thickness": 5.0, "hole_d": 5.5, "hole_pitch": 60.0, "rib_h": 25.0, "rib_t": 5.0}
def build(p):
    base = cq.Workplane("XY").box(p["length"], p["width"], p["thickness"], centered=(True, True, False))
    base = base.faces(">Z").workplane().pushPoints([(-p["hole_pitch"]/2, 0), (p["hole_pitch"]/2, 0)]).hole(p["hole_d"])
    rib = cq.Workplane("XY").box(p["rib_t"], p["width"], p["rib_h"], centered=(True, True, False))
    return base.union(rib)
'''

THIN_BOX = '''
import cadquery as cq
PARAMS = {"wall": 0.5, "size": 30.0, "height": 20.0}
def build(p):
    return (cq.Workplane("XY").box(p["size"], p["size"], p["height"], centered=(True, True, False))
            .faces(">Z").shell(-p["wall"]))
'''

T_SHAPE = '''
import cadquery as cq
PARAMS = {}
def build(p):
    stem = cq.Workplane("XY").box(10, 10, 30, centered=(True, True, False))
    top = cq.Workplane("XY").workplane(offset=30).box(60, 10, 5, centered=(True, True, False))
    return stem.union(top)
'''

BEAM = '''
import cadquery as cq
PARAMS = {}
result = cq.Workplane("XY").box(100, 10, 10, centered=False)
'''

SHAFT_HOUSING = '''
import cadquery as cq
PARAMS = {"bore": 8.3, "shaft": 8.0}
def build(p):
    return cq.Workplane("XY").box(30, 30, 20, centered=(True, True, False)).faces(">Z").workplane().hole(p["bore"])
'''
SHAFT = '''
import cadquery as cq
PARAMS = {"shaft": 8.0}
def build(p):
    return cq.Workplane("XY").circle(p["shaft"] / 2).extrude(40).translate((0, 0, -10))
'''


def write(name, src):
    p = os.path.join(FIX, name)
    with open(p, "w") as f:
        f.write(src)
    return p


def bracket():
    return write("bracket.py", BRACKET)


def thin_box():
    return write("thin_box.py", THIN_BOX)


def t_shape():
    return write("t_shape.py", T_SHAPE)


def beam():
    return write("beam.py", BEAM)


def housing():
    return write("housing.py", SHAFT_HOUSING)


def shaft():
    return write("shaft.py", SHAFT)


def good_cube_stl():
    p = os.path.join(FIX, "cube_good.stl")
    trimesh.creation.box((20, 20, 20)).export(p)
    return p


def open_cube_stl():
    """Cube with two triangles deleted: one rectangular hole in the top face."""
    m = trimesh.creation.box((20, 20, 20))
    top = np.where(m.face_normals[:, 2] > 0.9)[0]
    keep = np.setdiff1d(np.arange(len(m.faces)), top)
    m2 = trimesh.Trimesh(m.vertices, m.faces[keep], process=False)
    p = os.path.join(FIX, "cube_open.stl")
    m2.export(p)
    return p


def nonmanifold_stl():
    """Two cubes sharing exactly one edge -> edge used by 4 faces."""
    a = trimesh.creation.box((10, 10, 10))
    b = trimesh.creation.box((10, 10, 10))
    b.apply_translation([10, 10, 0])
    m = trimesh.util.concatenate([a, b])
    m.merge_vertices()
    p = os.path.join(FIX, "nonmanifold.stl")
    m.export(p)
    return p


def duplicate_faces_stl():
    m = trimesh.creation.box((20, 20, 20))
    m2 = trimesh.Trimesh(m.vertices, np.vstack([m.faces, m.faces[:2]]), process=False)
    p = os.path.join(FIX, "dupfaces.stl")
    m2.export(p)
    return p


def flipped_stl():
    m = trimesh.creation.box((20, 20, 20))
    f = m.faces.copy()
    f[0] = f[0][::-1]
    m2 = trimesh.Trimesh(m.vertices, f, process=False)
    p = os.path.join(FIX, "flipped.stl")
    m2.export(p)
    return p


def intersecting_stl():
    """Two overlapping cubes concatenated without boolean -> self-intersections + overlapping shells."""
    a = trimesh.creation.box((20, 20, 20))
    b = trimesh.creation.box((20, 20, 20))
    b.apply_translation([10, 5, 5])
    m = trimesh.util.concatenate([a, b])
    p = os.path.join(FIX, "intersecting.stl")
    m.export(p)
    return p


def oversize_stl():
    p = os.path.join(FIX, "oversize.stl")
    trimesh.creation.box((300, 20, 20)).export(p)     # fits diagonally? no: 300 > 260*sqrt2? fits rotated on +X up
    return p


def huge_stl():
    p = os.path.join(FIX, "huge.stl")
    trimesh.creation.box((300, 300, 300)).export(p)
    return p

BRIDGE = """
import cadquery as cq
PARAMS = {"gap": 8.0}
def build(p):
    g = p["gap"]
    l = cq.Workplane("XY").box(10, 10, 20, centered=(True, True, False)).translate((-(g / 2 + 5), 0, 0))
    r = cq.Workplane("XY").box(10, 10, 20, centered=(True, True, False)).translate(((g / 2 + 5), 0, 0))
    deck = cq.Workplane("XY").workplane(offset=20).box(g + 20, 10, 3, centered=(True, True, False))
    return l.union(r).union(deck)
"""


def bridge():
    return write("bridge.py", BRIDGE)

PENDANT = """
import cadquery as cq
PARAMS = {}
def build(p):
    stem = cq.Workplane("XY").box(10, 10, 30, centered=(True, True, False))
    top = cq.Workplane("XY").workplane(offset=30).box(60, 10, 5, centered=(True, True, False))
    hang = cq.Workplane("XY").workplane(offset=24).box(6, 6, 6.5, centered=(True, True, False)).translate((24, 0, 0))
    return stem.union(top).union(hang)
"""


def pendant():
    return write("pendant.py", PENDANT)

BOX = """
import cadquery as cq
PARAMS = {"x": 10.0, "y": 10.0, "z": 10.0}
def build(p):
    return cq.Workplane("XY").box(p["x"], p["y"], p["z"], centered=False)
"""


def box():
    return write("box.py", BOX)


TUBE = """
import cadquery as cq
PARAMS = {"ri": 5.0, "ro": 10.0, "length": 40.0}
def build(p):
    return cq.Workplane("XY").circle(p["ro"]).circle(p["ri"]).extrude(p["length"])
"""


def tube():
    return write("tube.py", TUBE)


OFFSET_CYL = """
import cadquery as cq
PARAMS = {"r": 10.0, "h": 20.0, "offset": 3.0}
def build(p):
    return cq.Workplane("XY").circle(p["r"]).extrude(p["h"]).translate((p["offset"], 0, 0))
"""


def offset_cylinder():
    return write("offset_cyl.py", OFFSET_CYL)
