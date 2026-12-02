# Spec reference (all lengths in `units`, converted to mm internally; angles in degrees)

## Top level
| key | meaning |
|---|---|
| units | mm (default), cm, m, in, ft, um. Any entry may override with its own `unit`. |
| source_drawing | reference shown in the report |
| default_tolerance | [minus, plus] used when a dimension has no tol |
| print_orientation | one of: "+Z up (as modelled)", "-Z up (flipped)", "+X up", "-X up", "+Y up", "-Y up" |
| orientation_locked | true stops the repair loop from re-orienting (e.g. strength depends on layer direction) |
| export | {format: stl or 3mf, tolerance_mm, angular_tolerance} |
| dimensions | list, see below |
| holes | list, see below |
| wall_thickness | {min_mm (override; else line_width x perimeters), samples, min_region_area_mm2} |
| supports | {policy: allowed / forbidden, overhang_threshold_deg (null = material value), max_bridge_mm, max_unsupported_area_mm2} |
| adjustable_params | [{param, addresses: ["wall_thickness"], max, margin_mm}] params repair may raise; never params that drive a specified dimension |
| repair | {allow_mesh_repair, max_hole_edges} |
| assembly / structural | optional inline versions of the separate files |

## Dimension entry
Common: id, name, type, nominal (null = NOT RUN, never invented), tol | tol_minus+tol_plus | [minus, plus], critical (default true),
source: specified | inferred (PASS downgraded to WARNING) | ambiguous (flagged for clarification), drives_param (+ param_scale) lets repair restore it.

| type | extra keys | measured from |
|---|---|---|
| bbox | axis x/y/z | CAD bounding box (never sufficient alone; engine warns) |
| face_distance | face_a, face_b: {normal, near} | distance between parallel planar CAD faces |
| hole_distance | hole_a, hole_b (hole ids) | centre distance perpendicular to hole axis |
| angle | face_a, face_b, convention between_faces (default) or between_normals | planar face normals |
| radius | near: point on/near the fillet or arc | CAD cylinder radius |
| wall_thickness | point (on the surface), direction (into material) | ray through exported mesh |
| volume | – | CAD solid volume (mm^3) |

Face selector: outward `normal` of the planar face + a `near` point; the closest matching face centre wins.

## Hole entry
id, position (any point on the axis line), axis, diameter, tol_diameter ([minus, plus] or symmetric), tol_position (radial),
depth (number or "through"), tol_depth, critical, drives_param. Checks: diameter (exact CAD cylinder), position, depth,
centre-line ray cast (through holes clear / blind bores not sealed). Mesh-only input falls back to section circle-fit with tessellation error.

## Assembly file
```json
{"units":"mm",
 "parts":[{"name":"housing","model":"housing.py","params":{},"transform":{"translate":[0,0,0],"rotate":{"axis":[0,0,1],"deg":0,"origin":[0,0,0]}}},
          {"name":"shaft","model":"shaft.step"}],
 "fits":[{"id":"F1","hole":{"part":"housing","near":[0,0,5]},"shaft":{"part":"shaft","near":[0,0,5]},"axis":[0,0,1],
          "fit_type":"clearance|transition|interference","min_clearance":0.15,"max_clearance":0.4,"max_axis_offset":0.05}],
 "allowed_contacts":[["housing","shaft"]],
 "collision_volume_tol_mm3":0.01,
 "motion":[{"part":"lid","type":"rotate","axis":[1,0,0],"origin":[0,20,30],"range":[0,110],"steps":36}]}
```
Clearances are diametral (hole Ø − shaft Ø). With printer calibration (xy_hole_shrink_mm, xy_outer_growth_mm) and material shrinkage
the effective printed clearance is judged; without calibration a passing fit is reported as WARNING.

## Structural file (FEA only runs when all of this is supplied)
```json
{"required": false,
 "material": {"E_xy_MPa":3000,"E_z_MPa":2600,"poisson":0.33,"tensile_strength_xy_MPa":45,"tensile_strength_z_MPa":25,"source":"filament TDS"},
 "accept_library_properties": false,
 "constraints":[{"type":"fixed","face":{"normal":[-1,0,0],"near":[0,5,5]}}],
 "loads":[{"face":{"normal":[1,0,0],"near":[100,5,5]},"force_N":[0,0,-10]}],
 "required_safety_factor": 2.0, "max_displacement_mm": 1.5, "mesh_size_mm": 2.0, "contact": "none"}
```
Faces are planar selectors in the model frame; the engine re-maps them into print orientation so Z = build (layer) axis.
