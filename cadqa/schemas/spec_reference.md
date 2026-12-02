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
| rotation | {axis, origin, rpm, max_unbalance_gmm (optional)} for rotating parts: mass_properties reports CG offset from the axis, static unbalance (g·mm) and unbalance force at rpm (N); max_unbalance_gmm makes the unbalance a pass/fail check |

## Mass properties (always run, informational)
Volume, solid mass (100% infill, material `density_g_cm3`), centre of gravity and inertia about the CG, from the CAD solid (OCP GProp) or,
for mesh-only input, from the mesh. Category "Dimensional compliance", non-critical, never required; a PASS does not fill the category.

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
| volume | - | CAD solid volume (mm^3) |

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
 "min_gaps":[{"a":"rotor","b":"housing","min":1.0}],
 "collision_volume_tol_mm3":0.01,
 "motion":[{"part":"lid","type":"rotate","axis":[1,0,0],"origin":[0,20,30],"range":[0,110],"steps":36}]}
```
Clearances are diametral (hole Ø − shaft Ø). With printer calibration (xy_hole_shrink_mm, xy_outer_growth_mm) and material shrinkage
the effective printed clearance is judged; without calibration a passing fit is reported as WARNING.
Every part pair not in allowed_contacts (plus every pair in min_gaps) gets an exact CAD solid-to-solid minimum distance
(BRepExtrema_DistShapeShape, closest points as location; mesh-only parts get a labelled vertex-to-surface estimate). Pairs in
min_gaps FAIL when the gap is below `min`; other pairs report the gap as a non-critical PASS. Overlapping parts report 0.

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

Cylindrical selector (constraints and loads, instead of `face`):
`{"cylinder": {"near": [x,y,z], "axis": [0,0,1], "diameter": 10, "kind": "hole" | "boss"}}`. `near` is a point on or near the
cylinder axis; `diameter` is a hint for picking the right cylinder. It selects the mesh surface triangles lying on that CAD cylinder
(radial distance from the axis within tolerance, inside its axial span). Supports `type: fixed`, `force_N` (distributed by area) and
`pressure_MPa` (applied along each triangle's own normal, pushing into the material: outward in a bore, inward on a boss).

Optional keys: `convergence: true` (or `{"refine": 1.5, "max_disp_change_pct": 5, "max_stress_change_pct": 15}`) re-solves the static
case with mesh size / 1.5 and adds a non-critical "Mesh convergence" check (PASS when max displacement changes ≤ 5% and peak von Mises
≤ 15%; WARNING otherwise). `modal`, `buckling`, `centrifugal` as before. The static deck also writes CalculiX's own nodal stresses
(integration points extrapolated to nodes) to fea_fields.npz as `s6_extrap`.

## Spec preview
`python3 -m cadqa preview --model part.py --spec spec.json [--structural s.json] [--params '{...}'] [--out dir]` resolves every
dimension face selector, hole and structural selector without running a test, prints a table and writes preview.json. WARNING when
the near point is more than 1 mm from the chosen face or axis, a hole diameter differs from the specified one by more than 20%, or a
selector finds nothing. Exit code 3 when any warning is raised.

## Project mode
`python3 -m cadqa project --dirs qa/a qa/b --out project_out [--title T] [--baseline old/project_summary.json] [--match-mm 5]`
reads each run's qa_report.json and defect_register.json and writes project_summary.json, project_summary.pdf and
project_dossier.pdf (summary followed by each run's inspection_sheet.pdf). With a baseline, defects are matched by part, ID prefix
and location (within --match-mm) and classed FIXED / STILL OPEN / NEW; parts not re-run are NOT RETESTED.
