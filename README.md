# cadqa: virtual engineering inspection lab for 3D-printed CAD models

Real tests, not visual judgement: OpenCASCADE kernel checks, Trimesh/Manifold mesh validation, ray-cast wall thickness,
exact CAD hole/feature measurement, clearance/collision/motion sweeps, overhang/bridge analysis, build volume, a real
PrusaSlicer run with G-code and layer-by-layer inspection, a six-orientation slicing study, and Gmsh + CalculiX FEA
(static, prestressed spinning modal with Southwell critical speeds, buckling) with orthotropic print-direction material.

Outputs: engineering results sheet (PDF) with heat maps, wear/failure points and zoom-ins; interactive 3D inspection
report (single HTML, three.js inlined); defect register; JSON/HTML QA report; history log.

    python3 -m cadqa env
    python3 -m cadqa selftest
    python3 -m cadqa run --model part.py --spec spec.json --printer sparkx_i7 --material petg --out qa/part

See cadqa/schemas/spec_reference.md and the cad-print-qa skill. three.js (MIT) is bundled in cadqa/assets.
