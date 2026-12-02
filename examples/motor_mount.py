import cadquery as cq
# Motor mount L-bracket: base plate with 4 bolt holes, upright with motor bore, side gussets.
PARAMS = {"base_l": 70.0, "base_w": 50.0, "base_t": 5.0, "up_h": 55.0, "up_t": 5.0,
          "bore_d": 22.0, "bore_z": 33.0, "bolt_d": 5.5, "bolt_dx": 25.0, "bolt_dy": 17.5,
          "bolt_x_error": 0.0, "gusset_t": 0.6, "gusset_h": 30.0, "gusset_l": 30.0}

def build(p):
    base = cq.Workplane("XY").box(p["base_l"], p["base_w"], p["base_t"], centered=(False, True, False))
    pts = [(p["up_t"] + 12 + p["bolt_x_error"], -p["bolt_dy"]), (p["up_t"] + 12, p["bolt_dy"]),
           (p["up_t"] + 12 + p["bolt_dx"] * 2 - 12, -p["bolt_dy"]), (p["up_t"] + 12 + p["bolt_dx"] * 2 - 12, p["bolt_dy"])]
    base = base.faces(">Z").workplane(origin=(0, 0, 0)).pushPoints(pts).hole(p["bolt_d"])
    up = cq.Workplane("XY").box(p["up_t"], p["base_w"], p["up_h"], centered=(False, True, False))
    bore = cq.Workplane("YZ").workplane(offset=-1).center(0, p["bore_z"]).circle(p["bore_d"] / 2).extrude(p["up_t"] + 2)
    up = up.cut(bore)
    body = base.union(up)
    for y in (-p["base_w"] / 2, p["base_w"] / 2 - p["gusset_t"]):
        g = (cq.Workplane("XZ").polyline([(p["up_t"], p["base_t"]), (p["up_t"] + p["gusset_l"], p["base_t"]), (p["up_t"], p["base_t"] + p["gusset_h"])])
             .close().extrude(-p["gusset_t"]).translate((0, y, 0)))
        body = body.union(g)
    return body
