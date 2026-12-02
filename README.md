# cadqa

A virtual engineering inspection engine for 3D CAD models that are headed to a 3D printer.

You give it a model (CadQuery script, STEP, STL or 3MF) and a JSON spec describing what the part must be. It runs real
tests against that spec and writes an engineering results sheet (PDF), an interactive 3D report, a defect register and
JSON reports. Every result comes from an executed test, a stated assumption or a stated limitation. When an input or a
tool is missing, the test reports NOT RUN rather than inventing a number.

cadqa is also the engine behind the `3dcad-qa` AI-assistant skill (see `skill/SKILL.md`), but it runs fine on its own.

## What it stands on

The geometry and the physics are done by established open-source tools. cadqa is the inspection logic around them:
choosing what to measure, judging results against the spec and printer, and reporting.

| Tool | Used for |
|---|---|
| OpenCASCADE (via CadQuery) | CAD kernel validity, exact face, hole and radius measurement |
| Trimesh, manifold3d | Mesh export, watertightness, manifold checks, ray-cast wall thickness, collisions |
| PrusaSlicer (command line) | A real slice with real G-code, layer-by-layer checks, a six-orientation study |
| Gmsh + CalculiX | FEA: linear static, buckling, and prestressed spinning modal analysis |
| matplotlib, WeasyPrint, three.js | Heat maps, the PDF results sheet, the interactive 3D report |

PrusaSlicer and CalculiX run as separate programs. See `THIRD_PARTY.md` for licences.

## What it checks

- CAD validity: solid count, closed shells, kernel errors.
- Dimensions against nominal and tolerance: bounding box, face distance, hole distance, angle, radius, wall thickness, volume.
- Holes: diameter, position and depth from the exact CAD cylinder, plus a ray cast down the bore for obstructions.
- Mesh: watertight, manifold, minimum wall thickness for the printer's line width and perimeters.
- Printability: overhang and bridge limits for the material, support policy, build volume.
- Slicing: a real PrusaSlicer run, G-code and layer inspection, filament use, print time and cost estimate.
- Assemblies: fits (clearance, transition, interference), collisions and motion sweeps.
- Structural (only when you supply material, constraints and loads): stress, safety factor, layer adhesion,
  displacement, buckling and spinning-disc critical speeds.

## Quick start

Tested on Ubuntu with Python 3.11. Other platforms need PrusaSlicer and CalculiX on the PATH; the install script
prints instructions for Windows and macOS.

```bash
# 1. System tools: PrusaSlicer, CalculiX, and libraries Gmsh needs (uses apt on Debian/Ubuntu)
git clone https://github.com/bully911210/cadqa && cd cadqa
bash scripts/install_system_deps.sh

# 2. The Python package
pip install git+https://github.com/bully911210/cadqa@v0.1.0

# 3. Check the environment: every module and tool should be found, not MISSING
cadqa env

# 4. Run the self-tests (each check is tested against a good and a deliberately defective fixture)
cadqa selftest

# 5. Inspect the example part
cadqa run --model examples/motor_mount.py --spec examples/motor_mount_spec.json \
    --printer sparkx_i7 --material petg --out qa/motor_mount
```

`python3 -m cadqa ...` works the same as `cadqa ...`.

Other commands:

- `cadqa template --out spec.json` writes a starter spec.
- `cadqa reinspect --dir qa/motor_mount --model examples/motor_mount.py --spec examples/motor_mount_spec.json --material petg`
  rebuilds the sheet and 3D report from a finished run without re-testing.
- `cadqa run ... --repair --max-iter 3` runs a traceable repair loop on the parametric source. It reverts any change
  that breaks a passing test and never changes a parameter that drives a specified dimension.

Spec fields are documented in `cadqa/schemas/spec_reference.md`. Printer profiles live in `cadqa/configs/printers/`
and materials in `cadqa/configs/materials/`. Material prices are assumptions; edit them to your supplier's price.

## Outputs

Written to the `--out` folder:

| File | Contents |
|---|---|
| `inspection_sheet.pdf` | Engineering results sheet: verdict, dimensional table, printability and structural heat maps, defect register with close-ups, slicer and orientation results, action list, what was not assessed |
| `inspection_viewer.html` | Single-file interactive 3D report: inspection modes on the geometry, clickable defect markers, section plane, deformation slider, measurement |
| `defect_register.json` | Every finding with ID, severity, location, measured value, limit and suggested correction |
| `qa_report.json`, `.html`, `.pdf` | Raw per-test results with every individual check |
| `errors.log` | Any test that crashed. Read it: a crashed test shows as FAIL, never as a pass |

A `qa_history.jsonl` log is appended in the parent folder.

## Verdicts

| Verdict | Meaning |
|---|---|
| PASS | Every required criterion was tested and passed |
| CONDITIONAL PASS | No critical failure, but warnings or outstanding checks remain |
| FAIL | A critical requirement failed |
| INCOMPLETE | A required test could not run (for example, the slicer or solver is not installed) |

Checks based on inferred rather than specified values are downgraded from pass to warning. Fit checks are warnings
until you enter printer calibration values measured from a printed test coupon. Structural results count towards the
verdict only when the spec marks them as required.

The command exits with 0 for PASS or CONDITIONAL PASS and 2 otherwise.

## Limits

Read these before relying on a result.

- **Young and not independently reviewed.** This is a v0.1 release. The self-tests compare against hand calculations
  and deliberately defective fixtures, but no third party has reviewed the engineering rules or the code.
- **FEA treats the print as solid orthotropic material.** Infill, voids and perimeter boundaries are not modelled, so
  stresses and stiffness are optimistic for sparse infill. Results are only as good as the material values, loads and
  constraints you supply.
- **Warp risk is a heuristic.** The thermal and warp map is a labelled geometric estimate, not a process simulation.
- **Not assessed without inputs.** Fatigue, wear, thermal stress, impact and fracture need data (load history, S-N
  curves, wear coefficients, expansion, toughness) and are listed as not assessed until supplied.
- **Slicer profiles are approximations.** The bundled printer profiles approximate the machines. Use `--slicer-ini`
  with a profile exported from your own slicer for results that match your setup.
- **A PASS is not a certification.** It means the model met the spec you wrote, under the tests that ran. It does not
  certify that the part is safe for any use, and it does not guarantee a successful print.

Do not use cadqa as the only check on a part whose failure could injure someone.

## Contributing

See `CONTRIBUTING.md`.

## Licence

GPL-3.0-or-later. See `LICENSE`. Bundled and runtime third-party components are listed in `THIRD_PARTY.md`.
