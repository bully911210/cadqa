# Engine 0.2 changes (cadqa/ modules and tests)

Six features, each proven by tests in `cadqa/tests/test_engine.py` on a known-good case and a known-bad or known-answer case.

## 1. Exact minimum gap in assemblies (`clearance.py`)
- For every part pair not in `allowed_contacts` (plus every pair listed in `min_gaps`), the exact CAD solid-to-solid minimum distance
  is computed on the transformed solids with `OCP.BRepExtrema.BRepExtrema_DistShapeShape`. The location is the midpoint of the two
  closest points, and both points are given in the explanation. Overlapping or touching solids report 0.
- New optional assembly key `min_gaps: [{"a": "rotor", "b": "housing", "min": 1.0}]`. A listed pair FAILs (critical) below `min`;
  unlisted pairs are reported as a non-critical PASS. Mesh-only parts get a labelled vertex-to-surface estimate (an upper bound).
- Gaps are also stored in `details.gaps`.
- Tests: `test_min_gap_exact_and_reported` (two boxes 0.5 mm apart measure 0.500 within 1e-3), `test_min_gap_limit_fails_and_passes`.

## 2. Spec preview (`preview.py`, `python3 -m cadqa preview`)
- Resolves every dimension face selector (face_distance, angle), hole_distance references, radius and wall_thickness points, every
  hole, and every structural constraint/load selector (planar and cylindrical) without running a test or a solver.
- Prints a table (id, kind, what was found, match distance, status) and writes `preview.json`.
- WARNING when the near point is more than 1 mm from the chosen face or axis, a hole diameter differs from the specified one by more
  than 20 percent, or a selector finds nothing. CLI exit code 3 when any warning is raised, 0 otherwise.
- Test: `test_preview_flags_wrong_selectors_only` (bracket with a near point 7 mm off a face, a hole specified as 8.0 mm where the
  model has 5.5 mm, and a load normal that matches no face; exactly those three are flagged).

## 3. Mesh convergence (`fea.py`)
- The static set-up and solve were refactored into `_solve_static` (mesh, constraints, loads, deck, CalculiX run, parse). The modal and
  buckling paths reuse the mesh, fixed set and loads of the base solve exactly as before.
- `convergence: true` (or a dict with `refine`, `max_disp_change_pct`, `max_stress_change_pct`) re-solves with mesh size / 1.5 and adds
  a non-critical "Mesh convergence" check. PASS when max displacement changes by 5 percent or less and peak von Mises by 15 percent or
  less; WARNING otherwise, with the explanation stating that peak stress at a sharp corner or constraint may not converge. Both
  meshes' values (size, nodes, max displacement, peak von Mises and its location) are in `details.convergence`. Reported results
  (maps, safety factor) still come from the base mesh.
- Measured: cantilever beam, tet10, h 5.0 vs 3.33 mm: 1.3321 vs 1.3337 mm (0.12 percent), stress change 1.2 percent: PASS.
  Same beam with linear tet4: 0.612 vs 1.057 mm (42 percent): WARNING "too coarse". T-shape with an unfilleted re-entrant corner,
  h 2.0 mm: displacement change 1.1 percent, peak stress change 23.7 percent at the corner: WARNING.
- Tests: `test_mesh_convergence_cantilever_pass`, `test_mesh_convergence_flags_coarse_linear_mesh`,
  `test_mesh_convergence_flags_stress_singularity`.

## 4. Loads and constraints on cylindrical faces (`fea.py`)
- Selector `{"cylinder": {"near", "axis", "diameter", "kind": "hole" | "boss"}}` in constraints and loads. The cylinder is found with
  `model.find_cylinder` in the print-oriented frame; surface triangles are selected when all three corners lie at the cylinder radius
  (tolerance max(0.005 mm, 0.1 percent of R)), inside its axial span, and the facet normal is roughly radial (excludes end-face
  triangles touching the rim). Constraint nodes are all nodes of those triangles.
- `pressure_MPa` is applied per triangle along its own facet normal, oriented into the material (outward in a bore, inward on a
  boss); `force_N` is distributed by area; `type: fixed` works as for planar faces. Load/constraint details record the found diameter,
  kind and axis end points.
- The static deck now also requests `*EL FILE S`; CalculiX's own nodal stresses (integration points extrapolated to the nodes and
  averaged by the solver) are stored in `fea_fields.npz` as `s6_extrap`. Existing fields are unchanged.
- Lame comparison (`test_internal_pressure_on_bore_matches_lame`): tube ri 5, ro 10, length 40 mm, fixed at one end, 2 MPa on the
  bore, h 2.0 mm. Extraction: hoop stress sigma_tt = e_t . S . e_t with e_t = (-sin, cos, 0), from `s6_extrap` at the bore-surface
  nodes (r = ri) within 2 mm of mid-length, averaged (72 nodes). Result 3.271 MPa vs Lame 3.333 MPa (-1.9 percent). The element-mean
  nodal field `s6` used for the maps reads 23 percent low at the bore because averaging element means smears the steep through-wall
  gradient; that is why the solver-extrapolated field is used for this comparison.
- Also tested: fixed constraint on the outer boss with a force on the bore, and a cylinder selector on a part with no cylinders stops
  the set-up ("not found") instead of guessing (`test_cylinder_constraint_and_force_and_missing_selector`).

## 5. Mass properties (`massprops.py`)
- New always-run, non-critical test `mass_properties` (last in `ALL_TESTS`, category "Dimensional compliance"): volume, solid mass from
  `density_g_cm3`, centre of gravity, inertia about the CG; OCP GProp on CAD, mesh integration for mesh-only input (WARNING if not
  watertight).
- Spec `rotation: {axis, origin, rpm, max_unbalance_gmm}` adds CG offset from the axis, static unbalance (g.mm) and unbalance force
  at rpm (N). `max_unbalance_gmm` makes the unbalance a pass/fail check (test stays non-critical, so the overall becomes CONDITIONAL
  PASS, not FAIL).
- `core.INFORMATIONAL` lists informational tests; `report.assess` ignores them in category roll-up unless they WARN or FAIL, and they
  are not in `REQUIRED_TESTS`. Defect prefix `MP`.
- Measured: cylinder r 10, h 20, 3 mm off axis, PLA: volume 6283.19 mm3 exact, mass 7.791 g, unbalance 23.37 g.mm, 2.307 N at
  3000 rpm. Tests: `test_mass_properties_offset_cylinder`, `test_mass_properties_is_informational_in_assessment`.

## 6. Project mode (`project.py`, `python3 -m cadqa project`)
- Reads each run's qa_report.json and defect_register.json and writes project_summary.json, project_summary.pdf (part verdict table:
  overall, print time, filament, solid mass, peak stress, safety factor, defect counts; all Critical and Major defects) and
  project_dossier.pdf (summary followed by each run's inspection_sheet.pdf, merged with pypdf, with bookmarks). WeasyPrint, A4
  landscape, inspection.py CSS.
- `--baseline old/project_summary.json`: retest table matching defects by part, defect ID prefix and location within `--match-mm`
  (default 5 mm; unlocated defects match on identical title), one-to-one nearest first, classed FIXED / STILL OPEN / NEW. Baseline
  defects of parts absent from the current project are classed NOT RETESTED rather than FIXED.
- Test: `test_project_dossier_and_retest` (two quick runs made inside the test; counts, page count of the dossier, and retest classes).

## Behaviour changes to existing features
- Every result list now includes `mass_properties` when all tests run (it is informational and does not change any verdict when it
  passes).
- Clearance results gain a "Minimum gap" check per non-allowed pair (non-critical PASS unless `min_gaps` sets a limit).
- The static FEA deck writes a .frd file (nodal stresses) next to the .dat; fea_fields.npz gains `s6_extrap`.
- `run.single_pass` load-direction estimate for the orientation study no longer crashes on loads without a planar `face`.
