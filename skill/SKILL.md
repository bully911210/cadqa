---
name: cad-print-qa
description: Virtual engineering inspection lab for 3D CAD models headed to a 3D printer. Runs real tests (CAD kernel, mesh, wall thickness, holes, fits, overhang, build volume, real PrusaSlicer slice, layer-by-layer G-code, orientation study, CalculiX FEA incl. spinning-disc modal and buckling) and delivers a PDF results sheet with heat maps, wear/failure points and zoom-ins, plus an interactive 3D inspection report.
---

# CAD print QA: virtual engineering inspection lab

Use this whenever a CAD model (CadQuery script, STEP, STL/3MF) must be checked before printing, or the user asks whether a part is "print ready", "strong enough", "will it fit", "test this model", "QA this", "run it through the inspection", or wants an engineering results sheet, heat maps, stress/thermal images, defect register or wear points for a part or assembly.

The governing rule: **never claim a model is print ready, strong, or correct from its appearance or because an STL exported.** Every claim in the deliverable must come from an executed test, a documented assumption, or a stated limitation. Missing inputs produce NOT RUN / NOT ASSESSED, never invented numbers.

## 1. Get the engine

The work is done by the `cadqa` Python engine (about 6k lines, 39 self-tests). Find it in this order:

1. `python3 -c "import cadqa"` succeeds, or a `cadqa_engine/` folder exists in the working directory or the user's connected folder.
2. An attached `cadqa_engine*.zip` (unzip into its own directory; it contains `cadqa/`).
3. If neither exists, ask the user to attach `cadqa_engine.zip` (it was delivered with this skill). Do not rewrite the engine from memory.

Run it with `PYTHONPATH=<dir containing cadqa>`.

Install and verify (Linux sandbox):

```bash
pip install --break-system-packages trimesh manifold3d rtree networkx scipy cadquery gmsh matplotlib weasyprint pytest
apt-get install -y prusa-slicer calculix-ccx libglu1-mesa libxcursor1 libxinerama1 libxft2 poppler-utils
python3 -m cadqa env        # dependency + tool report; fix anything MISSING before testing
python3 -m cadqa selftest   # 39 tests: every module proven against good AND deliberately defective fixtures
```

On Windows the slicer is `prusa-slicer-console.exe` and the solver `ccx.exe` (pass `--slicer-path`). If a tool cannot be installed, the dependent test reports NOT RUN and the overall verdict becomes INCOMPLETE. Say so; never simulate a slicer or solver.

## 2. Write the specification (this is where your judgment matters)

The engine tests against a JSON spec. Build it from the drawing, brief, README or parametric source. Run `python3 -m cadqa template --out spec.json` for a starter, and see `cadqa/schemas/spec_reference.md` for every field.

- **Dimensions**: give each one an `id`, `type` (`bbox`, `face_distance`, `hole_distance`, `angle`, `radius`, `wall_thickness`, `volume`), `nominal`, tolerance and `critical`. Pick feature-level dimensions (plate thickness, hole pitch, throat height). A bounding box alone proves nothing, and the engine warns about it.
- **Provenance**: `source: "specified"` when the drawing states it, `"inferred"` when you derived it (a passing inferred check is downgraded to WARNING), `"ambiguous"` when the drawing conflicts. If a value is missing, leave `nominal: null`. Never fill a gap with a plausible number.
- **Holes**: give position (any point on the axis), axis, diameter, asymmetric tolerance, `tol_position`, and `depth` (number or `"through"`). The engine measures the exact CAD cylinder and ray-casts the bore for obstructions or sealing skins.
- **Face selectors**: an outward `normal` plus a `near` point; the planar face nearest that point (true point-to-face distance) wins. Put `near` on the face itself. Add `r_min`, `r_max`, `centre` and `axis` to restrict a selector to an annulus (clamp rings, pressure areas).
- **Print orientation**: one of `+Z up (as modelled)`, `-Z up (flipped)`, `+X up`, `-X up`, `+Y up`, `-Y up`. Set `orientation_locked: true` when strength depends on the layer direction (spinning discs, load paths).
- **Supports**: `policy` is `allowed` or `forbidden`.
- **Repair permissions**: `drives_param` on a dimension or hole lets the repair loop restore it to nominal. `adjustable_params` lists parameters it may raise (for example wall thickness), up to a declared max. A parameter that drives a specified dimension is never changed to make another test pass.
- **Units**: any of `mm`, `cm`, `m`, `in`, `ft`, `um`. Internally everything is mm.

### Structural load case (only when the user gives real inputs)

Provide `material` (E_xy, E_z, poisson, XY and Z strengths, density) or set `accept_library_properties: true` only after the user accepts the typical-value library. Then add `constraints` (selector faces, fixed) and `loads`, each either `force_N` or `pressure_MPa`. Options:

- `centrifugal: {rpm, axis, origin}` for spinning parts.
- `modal: {modes, min_frequency_hz, critical_speed_margin_min}`. With centrifugal set, this runs a non-rotating modal and a prestressed spinning modal, then a Southwell fit per nodal-diameter family, giving disc flap critical speeds.
- `buckling: true`, plus `required_safety_factor`, `max_displacement_mm`, `mesh_size_mm`, and `required: true` when strength is an acceptance criterion.

The material is orthotropic, with Z as the build axis. Failure is checked as von Mises against XY strength and interlayer tension against Z (layer adhesion) strength. If loads, constraints or material are unknown, leave structural out: the report states that no strength claim is made.

For assemblies, write an assembly JSON (give each fit's hole and shaft a `diameter_hint` and a `near` point inside the cylinder's axial span, because coaxial cylinders are otherwise ambiguous) (`--assembly`) with parts, transforms, fits (`clearance`, `transition`, `interference`; diametral), allowed contacts and motion sweeps. Printer calibration (`xy_hole_shrink_mm`, `xy_outer_growth_mm` in the printer config) turns nominal fits into printed-fit predictions. Without it, a passing fit is reported as WARNING.

## 3. Run

```bash
python3 -m cadqa run --model part.py --spec spec.json --printer sparkx_i7 --material petg --out qa/part \
    [--assembly asm.json] [--structural fea.json] [--params '{"wall": 2}'] [--repair --max-iter 3] [--slicer-ini my_profile.ini]
```

- **Printers** are in `cadqa/configs/printers/` (`sparkx_i7`, `generic_220`). Copy one for a new printer: build volume, nozzle, line width, layer height, required perimeters, brim/skirt, calibration.
- **Materials** are in `cadqa/configs/materials/` (`pla`, `petg`, `pla_functional`), with overhang limit, bridge limit, shrinkage, density, typical mechanical values and price per kg (an assumption; edit it).
- **CadQuery scripts** expose `PARAMS` and `build(params)`, or set `result`. For a multi-part project, write one tiny wrapper per part that imports the project module and returns `part_x()`.
- Run independent parts in parallel (`xargs -P 2`). FEA with spinning modal takes about 1 to 3 minutes per part. The orientation study slices six orientations twice each.
- `python3 -m cadqa reinspect --dir qa/part --model part.py --spec spec.json --material petg` rebuilds the sheet and the 3D viewer from a finished run, without re-testing. Use it after engine or report fixes.
- `--repair` runs the traceable loop: diagnose, modify the parametric source or export, regenerate, retest. It reverts any change that breaks a passing test and stops with a human-intervention list when no safe fix exists.

## 4. What the engine produces (in `--out`)

| File | Contents |
|---|---|
| `inspection_sheet.pdf` | The engineering results sheet: executive assessment with verdict stamp; dimensional inspection table; printability maps (wall thickness, overhang, thermal/warp heuristic, composite); structural maps (von Mises, safety factor, layer adhesion, displacement at true scale and exaggerated, strain, principal stress, mode shape); defect register with a zoomed close-up per defect; manufacturing analysis (real slicer stats, toolpath previews, material per layer, orientation study, G-code and layer checks, cost); action register, repair log, not-assessed list, sign-off. |
| `inspection_viewer.html` | Self-contained interactive 3D report (three.js inlined): selectable inspection modes rendered on the geometry with legends, units and thresholds; clickable defect markers that fly to each location; section plane; transparency; deformation slider (true scale vs exaggerated); distance measurement; before/after; tabs for summary, defects, dimensions, structural, manufacturing and actions. |
| `defect_register.json` | Every finding with an ID (TH, ST, LA, SC, LG, HL, DM, GE, OH, BV, SL, LY, CL, WR, OR), severity, location, measured value, limit, deviation, correction and retest status. |
| `qa_report.json/.html/.pdf` | Raw per-test results with every check; `qa_history.jsonl` in the parent folder; `errors.log`. |

Verdicts: PASS (all required criteria passed), CONDITIONAL PASS (no critical failure, warnings or outstanding checks remain), FAIL (a critical requirement failed), INCOMPLETE (a required test could not run). Structural is required only when the spec marks it `required`.

## 5. Check before you deliver

1. Read `errors.log`. A crashed test appears as a FAIL with "Test execution". Fix the spec or report it; never hide it.
2. Render the PDF pages (`pdftoppm -r 70 -png inspection_sheet.pdf /tmp/pg`) and look at them: images present, colour scales meaningful, no orphan pages, callouts on the right features.
3. Sanity-check headline numbers against hand calculations or the user's own analysis (cantilever deflection, Euler buckling, first bending mode, disc burst). The self-tests show the expected agreement: deflection within 8%, modes within 3%, buckling within 5%.
4. Separate engine or spec mistakes from design findings before reporting. If a dimension "fails" by a large amount, check first that the selector picked the intended face. Ray-cast obstructions inside a bore are usually real: a later union filling an earlier cut.
5. Look for false positives: a defect at a fixed constraint is often a singularity (the register says so); "tiny isolated extrusions" can be skirt or brim fragments.

## 6. Deliver

- Send `inspection_sheet.pdf` with SendUserFile.
- Publish `inspection_viewer.html` as an artifact so it is shareable. It is one file, 1 to 3 MB.
- In the reply give the verdict, the critical and major defects by ID with measured value against limit, what was NOT assessed and why, and the single most valuable next action. Use plain language, with no hype.
- Do not write "print ready" unless the overall verdict is PASS, and even then add that physical print success is not guaranteed.

## Limits to state honestly

- Minimum wall rule: line width x perimeters for walls seen through XY; 2 layers (or first layer + 1) for flat skins along the build axis.
- Thermal/warp risk is a labelled geometric heuristic, not a process simulation.
- FEA treats the print as solid orthotropic material. Infill, voids and perimeter interfaces are not modelled, so results are optimistic for sparse infill.
- Fatigue, wear rate, thermal stress, impact and fracture need inputs (load history, S-N data, wear coefficients, CTE, toughness). They are listed as not assessed until those are supplied.
- Full-surface dimensional deviation needs a reference model; otherwise features are measured individually.
