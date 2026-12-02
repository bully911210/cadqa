---
name: 3dcad-qa
description: Virtual engineering inspection lab for 3D CAD models headed to a 3D printer. Runs real tests (CAD kernel, mesh, walls, holes, fits, gaps, overhang, build volume, real PrusaSlicer slice, layer-by-layer G-code, orientation study, mass and unbalance, CalculiX FEA with convergence, spinning-disc modal and buckling) and delivers a PDF results sheet with heat maps, defect zoom-ins and an interactive 3D report.
---

# 3dcad-qa: virtual engineering inspection lab

Use this whenever a CAD model (CadQuery script, STEP, STL/3MF) must be checked before printing, or the user asks whether a part is "print ready", "strong enough", "will it fit", "test this model", "QA this", "run it through the inspection", or wants an engineering results sheet, heat maps, stress images, a defect register or wear points for a part or assembly.

The governing rule: **never claim a model is print ready, strong, or correct from its appearance or because an STL exported.** Every claim in the deliverable must come from an executed test, a documented assumption, or a stated limitation. Missing inputs produce NOT RUN / NOT ASSESSED, never invented numbers.

## 1. Install the engine

The work is done by the open-source `cadqa` engine: https://github.com/bully911210/cadqa (GPL-3.0). Install the pinned release; never rewrite the engine from memory.

```bash
pip install --break-system-packages "cadqa @ git+https://github.com/bully911210/cadqa@v0.1.0"
# system tools (Debian/Ubuntu): slicer, solver, libraries
curl -fsSL https://raw.githubusercontent.com/bully911210/cadqa/v0.1.0/scripts/install_system_deps.sh | bash
cadqa env        # dependency and tool report; fix anything MISSING before testing
cadqa selftest   # every check proven against good AND deliberately defective fixtures
```

If GitHub is unreachable, ask the user to attach the release zip from the repo's Releases page and `pip install` it. On Windows the slicer is `prusa-slicer-console.exe` and the solver `ccx.exe` (pass `--slicer-path`). If a tool cannot be installed, the dependent test reports NOT RUN and the verdict becomes INCOMPLETE. Say so; never simulate a slicer or solver.

## 2. Write the specification (this is where your judgement matters)

The engine tests against a JSON spec built from the drawing, brief, README or parametric source. `cadqa template --out spec.json` gives a starter; `cadqa/schemas/spec_reference.md` in the repo lists every field.

- **Dimensions**: `id`, `type` (`bbox`, `face_distance`, `hole_distance`, `angle`, `radius`, `wall_thickness`, `volume`), `nominal`, tolerance, `critical`. Choose feature-level dimensions; a bounding box alone proves nothing.
- **Provenance**: `source: "specified"`, `"inferred"` (a pass is downgraded to WARNING) or `"ambiguous"`. A missing value stays `nominal: null`. Never fill a gap with a plausible number.
- **Holes**: position (a point on the axis inside the hole's span), axis, diameter, asymmetric tolerance, `tol_position`, `depth` (number or `"through"`).
- **Face selectors**: outward `normal` plus a `near` point on the face. Add `r_min`, `r_max`, `centre`, `axis` for an annulus. For curved faces use `{"cylinder": {"near", "axis", "diameter", "kind": "hole"|"boss"}}`.
- **Orientation**: `+Z up (as modelled)`, `-Z up (flipped)`, `+X up`, `-X up`, `+Y up`, `-Y up`; `orientation_locked: true` when strength depends on layer direction.
- **Supports** `policy`: `allowed` or `forbidden`. **Slicer** `slicer_overrides`: PrusaSlicer keys matching the user's real settings.
- **Rotating parts**: `rotation: {axis, origin, rpm, max_unbalance_gmm}` adds unbalance and centrifugal force.
- **Repair**: `drives_param` lets the repair loop restore a dimension; `adjustable_params` lists what it may raise. A parameter driving a specified dimension is never changed to pass another test.

**Always run `cadqa preview --model part.py --spec spec.json` before a full run.** It resolves every selector in seconds and warns when a face, hole or load picked the wrong feature. Fix every warning first; most false failures are spec mistakes.

### Structural load case (only with real inputs)

Give `material` (E_xy, E_z, poisson, XY and Z strengths, density), or `accept_library_properties: true` only after the user accepts typical values. Then `constraints` and `loads` (`force_N` or `pressure_MPa`, on planar or cylindrical selectors). Options: `centrifugal: {rpm, axis, origin}`; `modal: {modes, min_frequency_hz, critical_speed_margin_min}` (with centrifugal: prestressed modal plus Southwell flap critical speeds); `buckling: true`; `convergence: true` (re-solves on a finer mesh and reports the change); `required_safety_factor`, `max_displacement_mm`, `mesh_size_mm`, `required: true`. Balance self-equilibrated pressure cases. Without loads, constraints and material, leave structural out: the report states no strength claim is made.

### Assemblies (`--assembly asm.json`)

Parts with transforms, fits (`clearance`, `transition`, `interference`; diametral, each hole and shaft with `diameter_hint` and a `near` point inside its span), `allowed_contacts`, motion sweeps, and `min_gaps: [{"a", "b", "min"}]` for exact CAD gap limits. Printer calibration (`xy_hole_shrink_mm`, `xy_outer_growth_mm`) turns nominal fits into printed-fit predictions; without it a passing fit is a WARNING.

## 3. Run

```bash
cadqa run --model part.py --spec spec.json --printer sparkx_i7 --material petg --out qa/part \
    [--assembly asm.json] [--params '{"wall": 2}'] [--repair --max-iter 3] [--slicer-ini profile.ini]
cadqa project --dirs qa/a qa/b --out project --title "Name" [--baseline old/project_summary.json]
cadqa reinspect --dir qa/part --model part.py --spec spec.json --material petg
```

- Printers and materials live in the package `configs/`; copy one for a new printer or filament. Prices per kg are assumptions.
- CadQuery scripts expose `PARAMS` and `build(params)`, or set `result`. For multi-part projects write one small wrapper per part.
- Run parts in parallel two at a time. Spinning modal FEA takes 1 to 3 minutes per part; the orientation study slices six orientations twice.
- `project` builds the multi-part dossier and, with `--baseline`, the retest table (FIXED, STILL OPEN, NEW, NOT RETESTED). `reinspect` rebuilds reports without re-testing.

## 4. Outputs (in `--out`)

| File | Contents |
|---|---|
| `inspection_sheet.pdf` | Executive verdict; dimensional table; printability maps; structural maps (stress, safety factor, layer adhesion, displacement true and exaggerated, strain, principal stress, mode shape); defect register with zoom-ins; manufacturing (real slice, toolpaths, orientation study, G-code checks, cost); actions, repair log, not assessed, sign-off. |
| `inspection_viewer.html` | Self-contained 3D report: inspection modes on the geometry, clickable defects, section plane, deformation, measuring, before/after. |
| `defect_register.json` | Every finding with ID, severity, location, measured value, limit, correction and retest status. |
| `qa_report.json`, `preview.json`, `errors.log` | Raw results, selector preview, errors. |

Verdicts: PASS, CONDITIONAL PASS (warnings or outstanding checks), FAIL (critical requirement failed), INCOMPLETE (a required test could not run).

## 5. Check before you deliver

1. Read `errors.log`; a crashed test is a FAIL with "Test execution". Fix or report it, never hide it.
2. Render the PDF (`pdftoppm -r 70 -png inspection_sheet.pdf pg`) and look: images present, scales sensible, callouts on the right features.
3. Cross-check headline numbers by hand or against the user's own analysis. Treat a convergence WARNING at a sharp corner as a stress concentration, not a result.
4. Separate spec mistakes from design findings; a large dimensional "fail" usually means a wrong selector (rerun `preview`).
5. A defect at a fixed constraint is often a singularity; tiny isolated extrusions can be skirt fragments.

## 6. Deliver

- Send the sheet (or the project dossier); publish the viewer so it can be shared.
- Report the verdict, critical and major defects by ID with measured value against limit, what was NOT assessed and why, and the single most valuable next action. Plain language, no hype.
- Never write "print ready" unless the verdict is PASS, and even then say physical success is not guaranteed.

## Limits to state honestly

- Walls: line width x perimeters through XY; 2 layers for flat skins. Warp risk is a labelled heuristic, not a thermal simulation.
- FEA treats the print as solid orthotropic material, so it is optimistic for sparse infill, and it has no time or temperature effects yet: creep, heat softening and fatigue are not assessed. Printed housings are never containment for a bursting rotor.
- Data-sheet layer (Z) strengths are measured in ideal conditions; real printers are often much weaker across layers. Prefer the user's own printed test bars.
- Wear, impact, fracture and chemical exposure need inputs not modelled; they are listed as not assessed.
