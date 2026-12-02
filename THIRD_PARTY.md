# Third-party components

cadqa itself is licensed under GPL-3.0-or-later (see `LICENSE`). It bundles one third-party library and depends at
runtime on the tools and libraries below. Licences were checked against the sources listed at the end of this file
(December 2026). Check the upstream projects for the current terms of the version you install.

## Bundled in this repository

| Component | Files | Licence |
|---|---|---|
| three.js r170 | `cadqa/assets/three.module.min.js`, `cadqa/assets/OrbitControls.js` | MIT. Full text in `cadqa/assets/THREE_LICENSE` |

`OrbitControls.js` is the unmodified `examples/jsm/controls/OrbitControls.js` from the three.js r170 release. Both
files are inlined into each `inspection_viewer.html` report, so every generated report carries MIT-licensed code.

## External programs (invoked as separate processes)

cadqa calls these as separate command-line programs. It does not link to them or include their code.

| Program | Used for | Licence |
|---|---|---|
| PrusaSlicer (`prusa-slicer`, `prusa-slicer-console.exe`) | Slicing, G-code generation | AGPL-3.0 |
| CalculiX CrunchiX (`ccx`) | FEA solver | GPL-2.0 |

`scripts/install_system_deps.sh` also installs `poppler-utils` (GPL) for rendering PDF pages to images, and a few
X11/OpenGL runtime libraries that Gmsh needs on Linux. cadqa does not call poppler itself. `cadqa env` also reports
whether FreeCAD or OrcaSlicer are present; neither is used.

## Python libraries (imported)

| Library | Used for | Licence |
|---|---|---|
| Gmsh (`gmsh` Python API) | FEA meshing. Imported as a library in the cadqa process | GPL-2.0-or-later with the Gmsh exception |
| CadQuery | CAD scripting and model loading | Apache-2.0 |
| OCP (`cadquery-ocp`, OpenCASCADE bindings) | CAD kernel access | Apache-2.0 |
| Open CASCADE Technology (shipped inside OCP) | CAD kernel | LGPL-2.1 with the Open CASCADE exception 1.0 |
| Trimesh | Mesh handling, ray casting | MIT |
| manifold3d | Manifold checks and mesh booleans | Apache-2.0 |
| Rtree | Spatial index for Trimesh | MIT |
| NetworkX | Mesh connectivity | BSD-3-Clause |
| NumPy | Numerics | BSD-3-Clause (with bundled MIT, Zlib, 0BSD and CC0-1.0 parts) |
| SciPy | Numerics, fitting | BSD (BSD-3-Clause) |
| matplotlib | Heat maps and charts | Matplotlib licence (PSF-based) |
| WeasyPrint | HTML to PDF for the results sheet | BSD |
| pypdf | PDF assembly | BSD-3-Clause |
| pytest | `cadqa selftest` | MIT |

The `cadquery-ocp` wheels include the Open CASCADE shared libraries (for example `libTKernel`). These packages pull in
further transitive dependencies (VTK through CadQuery, among others) that cadqa does not use directly; they keep their
own licences.

Gmsh is the only GPL library imported into the cadqa process. GPL-2.0-or-later is compatible with distributing
cadqa under GPL-3.0-or-later.

## Sources used to verify licences

- three.js r170 licence: https://raw.githubusercontent.com/mrdoob/three.js/r170/LICENSE (and the bundled file's
  SPDX header). `OrbitControls.js` was compared byte for byte with
  https://raw.githubusercontent.com/mrdoob/three.js/r170/examples/jsm/controls/OrbitControls.js
- PrusaSlicer: Debian copyright file, https://metadata.ftp-master.debian.org/changelogs/main/s/slic3r-prusa/stable_copyright
- CalculiX: Debian copyright file, https://metadata.ftp-master.debian.org/changelogs/main/c/calculix-ccx/stable_copyright
- Gmsh: Debian copyright file, https://metadata.ftp-master.debian.org/changelogs/main/g/gmsh/stable_copyright ,
  PyPI metadata https://pypi.org/pypi/gmsh/json , and https://spdx.org/licenses/Gmsh-exception.html
- Open CASCADE Technology: Debian copyright file,
  https://metadata.ftp-master.debian.org/changelogs/main/o/opencascade/stable_copyright and
  https://dev.opencascade.org/doc/overview/html/occt_public_license.html
- Python libraries: PyPI JSON metadata (licence expression or classifier) at `https://pypi.org/pypi/<name>/json`
  for cadquery, cadquery-ocp, trimesh, manifold3d, rtree, networkx, numpy, scipy, matplotlib, weasyprint, pypdf,
  pytest.
