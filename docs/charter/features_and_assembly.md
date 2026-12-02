# Rule sheet: printed mechanical features, fits and assembly (FDM/FFF)

## Header
- **Discipline:** Printed mechanical features, bought-in hardware interfaces, fits and tolerance, and assembly feasibility for FDM/FFF parts.
- **Author persona:** Senior mechanical design engineer, 20 years designing functional FDM assemblies (enclosures, mechanisms, fixtures, jigs) with bearings, fasteners, inserts, snap fits and moving fits.
- **Scope:** FDM/FFF parts in PLA, PETG, ABS/ASA, PC, nylon and TPU, printed with 0.25 to 0.8 mm nozzles (defaults are for a 0.4 mm nozzle, 0.2 mm layers). Covers: heat-set insert bosses, self-tapping screw bosses, clearance holes and counterbores for metric screws, nut traps, ball bearing and magnet pockets, press fits, printed threads and gears, snap fits, living hinges, small features and text, horizontal holes, elephant foot, fit clearances, mesh faceting, tolerance stack-up, tool access, fastener spacing, bearing stress under heads and assembly order.
- **Out of scope:** SLA, SLS, MJF and metal printing (values here are not valid for them); injection-moulded parts; part strength under service load (covered by the structural sheet); minimum wall and thin ligament checks in general (the engine already has these; this sheet only adds hardware-specific limits); thermal, creep-life and fatigue-life prediction; electrical clearances.

### How to read the confidence marks
- **VERIFIED:** the limit was read in the cited source, which I opened.
- **HANDBOOK:** a widely published design-guide value, source opened, but it is a rule of thumb rather than a standard or manufacturer limit.
- **UNVERIFIED:** I could not find an open source that states the number. Guidance only; it can never fail a part.
- A rule's headline confidence is the lowest confidence of any limit in it that can fail a part. Where a rule mixes levels, each limit is marked.

### Conventions used by every rule
- **Diametral clearance** `c_d` = hole diameter minus shaft diameter, as modelled in CAD. **Gap per side** `c_r` = `c_d / 2`. Interference is negative clearance.
- **Extrusion width** `w` defaults to 1.125 x nozzle diameter (Prusa uses 0.45 mm for a 0.4 mm nozzle). **Layer height** `t_L` defaults to 0.2 mm.
- **Printer state:** `calibrated` (user declares hole compensation and flow are tuned) or `uncalibrated` (default). Several rules change verdict with this flag.
- **Hardware identification:** rules MF-02, MF-03, MF-06, MF-07, MF-08 need to know which bought-in part sits in a feature. The engine should accept a user tag (for example `insert:M3x5.7`, `bearing:608`, `nut:M4`) and should also propose a match automatically when a cylinder's diameter falls inside a table row's acceptance band. An auto-match is reported as "looks like a 608 pocket" and must be confirmed before it can fail a part.

---

## Rules

### MF-01 Fit clearance by fit type (with hole shrinkage)
- **Group:** B (fits and tolerance)
- **Failure prevented:** Shafts that will not enter holes, bearings that fall out or crack the housing, print-in-place mechanisms fused solid. This is the single most common reason a functional print goes back in the bin.
- **Check:** For every declared or auto-detected hole/shaft pair (coaxial cylinders, or a cylinder inside a cylinder in a print-in-place assembly), compute the modelled diametral clearance `c_d` and gap per side `c_r`. Classify the pair by declared fit type. Compare `c_r` with the table band; the PASS/FAIL verdict is on the modelled `c_r`. For holes in printed parts with axis vertical (parallel to Z), when the printer is `uncalibrated` also compute the effective gap after hole shrinkage, `c_r,eff = c_r - 0.1 mm`, and add a WARN (not a FAIL) if `c_r,eff` falls below the band. For print-in-place pairs, also check that the gap is uniform: report the minimum gap anywhere along the mating surfaces, not only at the nominal diameter.
- **Limit (gap per side `c_r`, 0.4 mm nozzle):**

| Fit type | Use | Default `c_r` (mm) | Acceptable band `c_r` (mm) | Diametral `c_d` (mm) |
|---|---|---|---|---|
| Press (hand or vice) | bearing OD in printed pocket, dowel in printed hole | -0.05 | -0.10 to -0.025 | -0.20 to -0.05 |
| Slip / locating | pin locates part, no play wanted, assembled by hand | +0.10 | +0.05 to +0.15 | +0.10 to +0.30 |
| Sliding / running | separate parts that slide or rotate freely | +0.20 | +0.15 to +0.30 | +0.30 to +0.60 |
| Print-in-place | parts printed already assembled | +0.30 | +0.30 to +0.50 | +0.60 to +1.00 |

  - Below the band: fit too tight. Above the band: fit too loose (Minor, except for Press where too loose means the part falls out: Major).
  - Nozzle scaling (guidance only, UNVERIFIED): `c_r(n) = c_r(0.4) x max(1, n / 0.4)`. Do not scale below 0.4 mm nozzle; small nozzles do not reliably print tighter gaps on hobby printers.
  - Hole shrinkage: vertical holes print smaller than modelled; deviation of about 0.1 mm per surface is typical, and the seam can add up to 0.4 mm locally (HANDBOOK).
- **Source:**
  - Prusa Knowledge Base, "Modeling with 3D printing in mind": "An initial good measurement for movable parts is at least 0.3 mm"; "An Original Prusa will be accurate to at least 0.2 mm". https://help.prusa3d.com/en/article/modeling-with-3d-printing-in-mind_164135/ (HANDBOOK)
  - Rahix, "Design for 3D-Printing" (blog): deviations of about ±0.1 mm per surface, seam artefacts up to 0.4 mm; clearance fits need a gap larger than 2x printer tolerance; print-in-place clearance 0.3 mm. https://blog.rahix.de/design-for-3d-printing/ (HANDBOOK)
  - University of Zurich Additive Manufacturing, "Design Guideline FDM": clearance for moving or connecting parts 0.5 mm. https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf (HANDBOOK)
  - University of Louisville AMIST, "Design rules for FFF 3D printing cheat sheet": clearance about 0.3 mm loose, about 0.15 mm tight. https://louisville.edu/amist/amist-print-farm/design-rules-for-fff-3d-printing-cheat-sheet (HANDBOOK)
  - Sovol, "3D Printing Bearing Housings": press fit 0.05 to 0.10 mm per side as a starting point; about 0.2 mm added to the hole diameter for a slip fit. https://www.sovol3d.com/blogs/news/3d-printing-bearing-housings-how-to-design-and-fit-bearings-in-fdm-parts (HANDBOOK)
  - University of York Technical Support, "3DP Tolerances and Fits": 26 mm bearing in ASA, -0.1 mm on diameter pushed in by hand, -0.2 mm needed heavy force. https://uoy.atlassian.net/wiki/spaces/TSS/pages/286918165/3DP+Tolerances+and+Fits (HANDBOOK)
  - Sources disagree on whether their figures are per side or diametral (Prusa's "gap between parts" is per side; Louisville and UZH do not say). I chose per-side values that sit inside every source's range when read either way, and 0.3 mm per side for print-in-place because two sources state it explicitly.
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major. A too-tight fit means a reprint or a split part; a fused print-in-place mechanism is scrap.
- **Inputs needed:** Fit type per pair (otherwise NOT ASSESSED for that pair), nozzle diameter (default 0.4), printer state (default `uncalibrated`).
- **Measurable from CAD alone?** Partly. Geometry is exact from CAD; the real printed size depends on printer calibration, which only a test coupon proves.
- **Benchmark part:** 20 x 20 x 10 mm block with a vertical Ø8.00 hole, and a separate Ø7.60 pin declared Sliding, printer `calibrated`: `c_r` = 0.20, PASS. Same pair with printer `uncalibrated`: PASS with WARN (`c_r,eff` = 0.10, below 0.15). Pin Ø7.90 declared Sliding: `c_r` = 0.05, FAIL (too tight). Print-in-place: Ø10.0 axle in Ø10.4 bore, `c_r` = 0.20, FAIL (below 0.30).

### MF-02 Clearance holes and counterbores for metric screws
- **Group:** A (features and hardware library)
- **Failure prevented:** Screws that bind or will not pass, heads standing proud of a mating face, counterbores so tight the head cannot seat or the hex key cannot enter.
- **Check:** For each hole tagged (or auto-matched) as a screw clearance hole for size M, measure the modelled diameter `d_h`. For each counterbore, measure counterbore diameter `D_cb` and depth `H_cb`. Compare with the table. For printed holes, the "printed" column applies (ISO value plus the MF-01 shrink allowance when `uncalibrated`). Auto-match band: a through hole is proposed as M-size clearance if `d_h` is between nominal M and the ISO 273 coarse value + 0.4 mm.
- **Limit:**

| Size | ISO 273 fine (H12) | ISO 273 medium (H13) | ISO 273 coarse (H14) | Printed default d_h (uncalibrated) | SHCS head dk max | SHCS head k max | Counterbore D_cb min | Counterbore depth H_cb min |
|---|---|---|---|---|---|---|---|---|
| M2 | 2.2 | 2.4 | 2.6 | 2.4 | 3.80 | 2.00 | 4.8 | 2.0 |
| M2.5 | 2.7 | 2.9 | 3.1 | 2.9 | 4.50 | 2.50 | 5.5 | 2.5 |
| M3 | 3.2 | 3.4 | 3.6 | 3.4 | 5.50 | 3.00 | 6.5 | 3.0 |
| M4 | 4.3 | 4.5 | 4.8 | 4.5 | 7.00 | 4.00 | 8.0 | 4.0 |
| M5 | 5.3 | 5.5 | 5.8 | 5.5 | 8.50 | 5.00 | 9.5 | 5.0 |
| M6 | 6.4 | 6.6 | 7.0 | 6.6 | 10.00 | 6.00 | 11.0 | 6.0 |
| M8 | 8.4 | 9.0 | 10.0 | 9.0 | 13.00 | 8.00 | 14.0 | 8.0 |

  - FAIL if `d_h` < ISO 273 fine value (screw will bind once the hole prints small). WARN if `d_h` < medium on an `uncalibrated` printer. WARN if `d_h` > coarse + 0.5 mm (loose location, small head bearing annulus; see MF-16).
  - Counterbore: FAIL if `D_cb` < dk max + 0.5 mm (head will not seat in a printed counterbore). Table value is dk max + 1.0 mm, which matches the MISUMI counterbore diameters for M3 to M8; M2 and M2.5 extend the same rule. FAIL if `H_cb` < k max when the drawing calls for a flush or recessed head. Advisory: add 0.2 to 0.5 mm extra depth for a recessed head (UNVERIFIED margin).
- **Source:**
  - ISO 273 clearance holes, as reproduced in Albany County Fasteners, "Clearance Hole Chart" (cites ISO 273; Close H12, Normal H13, Loose H14). https://www.albanycountyfasteners.com/media/6b/b8/g0/1764944339/clearance-hole-chart.pdf (VERIFIED: values read in the chart; ISO 273 itself is paywalled)
  - MISUMI, "Metric socket head cap screws dimensions" (head diameter, head height, hex socket size). https://us.misumi-ec.com/blog/metric-socket-head-cap-screws-dimensions/ (VERIFIED)
  - MISUMI technical data p2847, counterbore table for hexagon socket head cap screws (D' = 6.5, 8, 9.5, 11, 14 for M3 to M8). https://id.misumi-ec.com/pdf/tech/mech/p2847.pdf (VERIFIED)
  - 3D Verkstan, "Designing for 3D printing": suggests about 3.4 mm as a starting hole for an M3 screw, which agrees with ISO 273 medium. https://support.3dverkstan.se/article/38-designing-for-3d-printing (HANDBOOK)
  - **Headline confidence: VERIFIED.**
- **Severity if violated:** Major. A binding screw is fixable with a drill, but a proud head on a mating face stops the assembly closing.
- **Inputs needed:** Screw size per hole (tag) or acceptance of auto-match; head type (socket head assumed; button and countersunk heads need their own head table, otherwise NOT ASSESSED); printer state.
- **Measurable from CAD alone?** Yes for geometry; real hole size depends on calibration (MF-01).
- **Benchmark part:** 10 mm plate with an M3 hole Ø3.4 and counterbore Ø6.5 x 3.2 deep: PASS. Same plate with hole Ø3.1: FAIL (below ISO fine 3.2). Counterbore Ø5.8: FAIL (below 5.5 + 0.5 = 6.0).

### MF-03 Heat-set insert boss (hole, depth, wall)
- **Group:** A
- **Failure prevented:** Inserts that spin, pull out, sink crooked, or split the boss; molten plastic pushed into a blind hole so the screw bottoms out.
- **Check:** For each hole tagged (or auto-matched) as a heat-set insert seat: measure hole diameter `D_h`, hole depth `H_h` (blind) or note through hole, and the minimum wall `W_min` from the hole surface to any outer surface of the boss or part (the radial ligament, measured all round). Compare with the table for the declared insert. Auto-match band: hole within ±0.2 mm of a table `D3` value and depth at least 0.8 x L.
- **Limit (CNC Kitchen standard inserts; other brands: use the maker's own table):**

| Insert | Length L | Insert OD D1 | Hole D3 | Min wall W | Min blind hole depth | Min boss OD (D3 + 2W) |
|---|---|---|---|---|---|---|
| M2 x 3.0 | 3.0 | 3.6 | 3.2 | 1.3 | 4.0 | 5.8 |
| M2.5 x 4.0 | 4.0 | 4.6 | 4.0 | 1.6 | 5.0 | 7.2 |
| M3 x 5.7 | 5.7 | 4.6 | 4.0 | 1.6 | 6.7 | 7.2 |
| M4 x 8.1 | 8.1 | 6.3 | 5.6 | 2.1 | 9.1 | 9.8 |
| M5 x 9.5 | 9.5 | 7.1 | 6.4 | 2.6 | 10.5 | 11.6 |
| M6 x 12.7 | 12.7 | 8.7 | 8.0 | 3.3 | 13.7 | 14.6 |

  - Hole: FAIL if `D_h` > D3 + 0.2 mm (insert will spin) or `D_h` < D3 - 0.3 mm (excess displaced plastic, crooked insert). The tolerance band is UNVERIFIED; CNC Kitchen advises tuning with a test part, its own M3 coupon spans 4.0 to 4.4 mm.
  - Depth: blind hole depth >= L + 1.0 mm (VERIFIED: "about 1 mm" deeper than the insert). Through holes need no extra depth.
  - Wall: FAIL if `W_min` < W.
  - Cross-check: an alternative chart (Accu) gives the same pilot holes for M3 (4.0), M4 (5.6), M5 (6.4), M6 (8.0), and 3.0 to 3.2 mm for typical M2 inserts.
- **Source:**
  - CNC Kitchen threaded insert set, product comparison table (L, D1, D3, W). https://3djake.com/cnc-kitchen/threaded-inserts-set-standard and https://3djake.com/cnc-kitchen/threaded-inserts-m3-standard (VERIFIED)
  - CNC Kitchen, "Tips and Tricks for Heat-Set Inserts used in 3D printing": blind hole about 1 mm deeper than the insert; through holes need not be longer; tune diameter with a test part. https://www.cnckitchen.com/blog/tipps-amp-tricks-fr-gewindeeinstze-im-3d-druck-3awey (VERIFIED)
  - Accu, "Threaded insert hole size charts for 3D printing". https://accu.co.uk/p/488-threaded-insert-hole-size-charts-for-3d-printing-pla-petg-resin (VERIFIED for pilot holes)
  - Note: the CNC Kitchen table lists an M8 row identical to M6 for L, D1 and W; I left M8 out until checked against the maker's poster.
  - **Headline confidence: VERIFIED.**
- **Severity if violated:** Critical for wall (split boss is found only after assembly, often in service); Major for hole diameter and depth.
- **Inputs needed:** Insert brand and size (or accept auto-match). If brand is not CNC Kitchen or equivalent dimensions, NOT ASSESSED unless the user supplies L, D3, W.
- **Measurable from CAD alone?** Yes.
- **Benchmark part:** Cylinder boss Ø7.2 x 10 with M3 insert hole Ø4.0 x 7.0 deep: PASS (W = 1.6, depth 7.0 >= 6.7). Boss Ø6.4 with same hole: FAIL (W = 1.2 < 1.6). Hole Ø4.0 x 5.7 deep blind: FAIL (depth < 6.7).

### MF-04 Elephant foot on mating faces
- **Group:** A
- **Failure prevented:** The first layers flare outwards, so a face printed on the bed will not sit flush, a hole that starts at the bed is undersized at its mouth, and a box lid that mates on its bottom edge will not close.
- **Check:** Identify the build-plate face (lowest Z face in the declared print orientation). For every edge on that face that belongs to (a) an external surface that mates with another part, or (b) a hole or pocket that receives a pin, shaft, bearing, insert or nut, measure the edge chamfer or fillet. Holes whose mouth is on the build-plate face need an internal chamfer or countersink.
- **Limit:** Edge break >= 0.4 mm at 45 degrees (chamfer leg) or radius >= 0.4 mm on qualifying edges. Recommended 0.5 to 1.0 mm. Sources: 0.4 to 1.0 mm depending on first-layer and layer heights (3D Verkstan); a 45 degree chamfer or radius on all edges touching the build plate (Hubs). I chose 0.4 mm as the fail limit because it is the lower end of the only numeric range found.
- **Source:**
  - Hubs, "How to design parts for FDM 3D printing": elephant's foot affects assembly; fix with a 45 degree chamfer or radius on edges touching the build plate. https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/ (HANDBOOK)
  - 3D Verkstan, "Designing for 3D printing": bottom chamfer between 0.4 mm and 1 mm depending on first-layer and remaining layer heights. https://support.3dverkstan.se/article/38-designing-for-3d-printing (HANDBOOK)
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Minor for external faces (sanding fixes it), Major for fit holes on the bed face (a press-fit bearing seat with a flared mouth is out of tolerance).
- **Inputs needed:** Print orientation (default: the orientation in the file; if not declared, NOT ASSESSED); which faces mate (from assembly context, else external edges only).
- **Measurable from CAD alone?** Yes, given orientation.
- **Benchmark part:** 30 x 30 x 5 mm plate with a Ø22 bearing pocket opening on the bed face: with 0.5 x 45 degree chamfer PASS; with sharp edge FAIL.

### MF-05 Horizontal hole shape and minimum hole diameter
- **Group:** A
- **Failure prevented:** Round holes with horizontal axes sag at the top (unsupported overhang), so pins and bolts will not pass; very small holes close up entirely.
- **Check:** (1) Every hole: measure diameter; flag if below minimum. (2) Holes whose axis is within 15 degrees of horizontal in the print orientation and which carry a fit (MF-01, MF-02, MF-07): check the roof profile. Accept if the roof is a teardrop (two 45 degree flanks from horizontal meeting at a 90 degree apex) or a flat roof (bridge) placed at least 0.4 mm above the theoretical circle. Flag a plain circle.
- **Limit:**
  - Minimum printed hole diameter: 2.0 mm (FAIL below 2.0 mm for through holes meant to stay open; recommend drilling for anything smaller).
  - Horizontal fit holes: teardrop with 90 degree apex for small holes (Rahix example Ø4), flat roof 0.4 mm above the circle for larger holes (Rahix example Ø10). Plain round horizontal hole: WARN if Ø < 5 mm (short bridge, minor droop), FAIL if Ø >= 5 mm and the hole carries a fit (bridges sag beyond 5 mm per Hubs).
  - Overhang limit used for the teardrop flank: 45 degrees from vertical (Hubs, UZH); Prusa reports 45 to 60 degrees typical and up to 75 degrees on printers with 360 degree cooling, so 45 degrees is the safe default.
- **Source:**
  - University of Zurich AM, "Design Guideline FDM": holes minimum diameter 2.0 mm; overhangs to 45 degrees. https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf (HANDBOOK)
  - University of Louisville AMIST cheat sheet: hole size > Ø2 mm. https://louisville.edu/amist/amist-print-farm/design-rules-for-fff-3d-printing-cheat-sheet (HANDBOOK)
  - Rahix, "Design for 3D-Printing": teardrop with 90 degree apex for small horizontal holes; flat roof 0.4 mm above the theoretical circle for large holes. https://blog.rahix.de/design-for-3d-printing/ (HANDBOOK)
  - Hubs, "How to design parts for FDM 3D printing": overhangs up to 45 degrees; bridges under 5 mm avoid sagging. https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/ (HANDBOOK)
  - Prusa, "Modeling with 3D printing in mind": 45 to 60 degree overhangs, up to 75 degrees with 360 degree cooling. https://help.prusa3d.com/en/article/modeling-with-3d-printing-in-mind_164135/ (HANDBOOK)
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major for fit holes (bolt or pin will not pass without drilling); Minor otherwise.
- **Inputs needed:** Print orientation.
- **Measurable from CAD alone?** Yes, given orientation.
- **Benchmark part:** Bracket with a horizontal Ø8 pivot hole: teardrop profile PASS; plain circle FAIL. Vertical Ø1.5 hole: FAIL (below 2.0).

### MF-06 Nut traps
- **Group:** A
- **Failure prevented:** Nuts that will not go in, nuts that spin when the screw is tightened, or nuts that sit proud and stop the screw from pulling the joint together.
- **Check:** For each hexagonal pocket tagged (or auto-matched) as a nut trap: measure across-flats `s_p`, depth `m_p`, and confirm the hexagon is a hexagon (six flats) rather than a round hole. Check that the insertion direction (axial, or sideways slot) has a clear path from outside (see MF-10). Check minimum wall around the trap against MF-13.
- **Limit:**

| Size | Nut s max (ISO 4032) | Nut e min | Nut m max (ISO 4032) | Trap across flats s_p | Trap depth m_p min |
|---|---|---|---|---|---|
| M2 | 4.0 | 4.32 | 1.6 | 4.2 | 1.6 |
| M2.5 | 5.0 | 5.45 | 2.0 | 5.2 | 2.0 |
| M3 | 5.5 | 6.01 | 2.4 | 5.7 | 2.4 |
| M4 | 7.0 | 7.66 | 3.2 | 7.2 | 3.2 |
| M5 | 8.0 | 8.79 | 4.7 | 8.2 | 4.7 |
| M6 | 10.0 | 11.05 | 5.2 | 10.2 | 5.2 |
| M8 | 13.0 | 14.38 | 6.8 | 13.2 | 6.8 |

  - Across flats: `s_p` = s + 0.2 mm (0.1 mm per side, a loose fit per Hubs). FAIL if `s_p` < s + 0.05 (nut will not enter); WARN if `s_p` > s + 0.5 (nut may cam out and spin once flats wear).
  - Depth: FAIL if `m_p` < m max where the nut must sit flush or below. Note older DIN 934 nuts are thinner at M5 to M8 (4.0, 5.0, 6.5); designing to ISO 4032 covers both.
  - Round pocket used as a nut trap: FAIL (nut spins).
- **Source:**
  - ISO 4032:1979 dimension table (public sample from iTeh). https://cdn.standards.iteh.ai/samples/9723/e2a2825370ad47b0913139e52ac1b277/ISO-4032-1979.pdf (VERIFIED for s, e, m)
  - Westfield Fasteners, "Nut Hex M" (DIN 934 values, notes supersession by ISO 4032). https://www.westfieldfasteners.co.uk/Standards/Nut_Hex_M.html (VERIFIED)
  - Hubs, "How to assemble 3D printed parts with threaded fasteners": 0.2 mm offset around the nut (0.1 mm each side) for a loose fit; may need increasing above M12. https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ (HANDBOOK)
  - **Headline confidence: HANDBOOK** (nut dimensions VERIFIED, clearance HANDBOOK).
- **Severity if violated:** Major. A trap that is too small usually cannot be rescued without melting the nut in, which distorts the part.
- **Inputs needed:** Nut size (tag or auto-match: hexagon whose across-flats is within s to s + 0.6 mm of a table row).
- **Measurable from CAD alone?** Yes.
- **Benchmark part:** Block with M3 trap 5.7 AF x 2.6 deep: PASS. 5.5 AF: FAIL (nut s max is 5.5, zero clearance). Ø6.2 round pocket: FAIL (not hexagonal).

### MF-07 Ball bearing and magnet pockets
- **Group:** A
- **Failure prevented:** Bearings that fall out, are crushed out of round (rough running, early failure), or rub their seals on a housing shoulder; magnets that will not fit, fall out, or are demagnetised by heat.
- **Check:**
  - Bearings: for each pocket tagged (or auto-matched) to a bearing designation, measure pocket diameter `D_p`, depth `B_p`, the diameter of any housing shoulder or lip `D_sh` that the outer ring rests against, and on the shaft side the shoulder diameter `d_sh`. Apply MF-01 Press or Slip bands relative to bearing OD D. Check MF-04 chamfer at the pocket mouth and MF-15 hoop stress in the housing wall.
  - Magnets: for each pocket tagged to a magnet (diameter x height), measure diameter and depth.
- **Limit (bearing dimensions):**

| Bearing | d | D | B | Housing shoulder Da max | Shaft shoulder da min | Press pocket D_p (D - 0.10) | Slip pocket D_p (D + 0.20) |
|---|---|---|---|---|---|---|---|
| 623 | 3 | 10 | 4 | supply | supply | 9.90 | 10.20 |
| 624 | 4 | 13 | 5 | supply | supply | 12.90 | 13.20 |
| 625 | 5 | 16 | 5 | supply | supply | 15.90 | 16.20 |
| 626 | 6 | 19 | 6 | supply | supply | 18.90 | 19.20 |
| 688 | 8 | 16 | 5 | supply | supply | 15.90 | 16.20 |
| 608 | 8 | 22 | 7 | 20 | 10 | 21.90 | 22.20 |
| 6000 | 10 | 26 | 8 | 23.5 | 12.5 | 25.90 | 26.20 |
| 6001 | 12 | 28 | 8 | 25.5 | 14.5 | 27.90 | 28.20 |
| 6002 | 15 | 32 | 9 | 29.5 | 17.5 | 31.90 | 32.20 |
| 6003 | 17 | 35 | 10 | 32.5 | 19.5 | 34.90 | 35.20 |

  - Pocket diameter: Press band `D_p` = D - 0.20 to D - 0.05; default D - 0.10. Slip (bearing glued or clamped) `D_p` = D + 0.10 to D + 0.30; default D + 0.20. Outside both bands: FAIL.
  - Depth: `B_p` >= B for a flush seat. WARN if `B_p` < B - 0.5 (ring proud, clamp may load the bearing axially).
  - Shoulders: FAIL if housing shoulder or lip diameter `D_sh` > Da max (the shoulder touches the seals or inner ring); FAIL if shaft shoulder `d_sh` < da min (shoulder misses the inner ring). Miniature 62x/688 abutment values were not found in an open source; user must supply them, otherwise NOT ASSESSED for shoulders.
- **Limit (magnets):** Glued fit: pocket diameter = magnet diameter + 0.30 mm, pocket depth = magnet height + 0.30 mm (All3DP worked example). Press fit: diameter at or slightly below magnet diameter (no number published; use MF-01 Press band). Advisory: keep magnets below 70 degrees C long term, so do not embed by heat staking (All3DP).
- **Source:**
  - Schaeffler data sheet for deep groove ball bearing 608 (d 8, D 22, B 7, r min 0.3, da min 10, Da max 20, ra max 0.3), via RS. https://docs.rs-online.com/4e0c/A700000009419801.pdf (VERIFIED)
  - MIKI PULLEY, "Ball Bearing Standard Dimensions Table, excerpt from JIS B 1512-1:2011" (6000 to 6003 d, D, B, rs min, DH max, ds min). https://www.mikipulley.co.jp/en/resources/standards-bearing-mounting-dimensions (VERIFIED)
  - igus, "Ball bearing dimension table" (623, 624, 625, 626, 608, 688, 6000 to 6002 d, D, B). https://www.igus.co.uk/ball-bearings/wiki/ball-bearing-dimension-table (VERIFIED)
  - Sovol and University of York for the press and slip allowances (see MF-01). (HANDBOOK)
  - All3DP, "How to use magnets in your 3D printing projects": Ø6.00 x 3.00 magnet in a Ø6.30 x 3.30 hole for a glued fit; keep generic magnets below 70 degrees C long term. https://all3dp.com/2/how-to-embed-magnet-in-3d-print/ (HANDBOOK)
  - I could not open SKF or NSK product pages as text (both render by script); Schaeffler and the JIS excerpt stand in for them. The NSK miniature catalogue opened but its table text was too scrambled to read reliably.
  - **Headline confidence: HANDBOOK** (bearing dimensions VERIFIED, fit allowances HANDBOOK).
- **Severity if violated:** Major for pocket diameter and shoulders (bearing falls out or binds); Critical if a press pocket also fails MF-15 (housing cracks, often days later).
- **Inputs needed:** Bearing designation or magnet size (tag or auto-match: pocket within D - 0.3 to D + 0.4 of a table D); fit intent (press or slip); printer state.
- **Measurable from CAD alone?** Yes for geometry. Whether a printed press fit holds depends on material and calibration; a test coupon is the only proof.
- **Benchmark part:** Housing Ø40 x 10 with 608 pocket Ø21.90 x 7.0, shoulder lip Ø20.0: PASS. Pocket Ø22.50: FAIL (outside both bands). Lip Ø21.0: FAIL (> Da max 20). Magnet Ø6 x 3 in Ø6.0 x 3.0 pocket declared glued: FAIL (needs 6.3 x 3.3).

### MF-08 Self-tapping screw bosses
- **Group:** A
- **Failure prevented:** Bosses that split along layer lines when the screw is driven, or pilot holes so large the thread strips at low torque.
- **Check:** For each hole tagged as a self-tapping (thread-forming) screw seat of nominal diameter `d1`: measure pilot diameter `d_h`, boss outer diameter `d_T` (or minimum radial wall, `(d_T - d_h)/2`), and any lead-in counterbore `d_C`. Measure engagement depth `L_e` (length of pilot hole in solid material).
- **Limit:**

| Screw d1 | Pilot d_h at 0.7 d1 | Pilot d_h at 0.8 d1 (FDM default) | Boss OD d_T = 2 d1 | Lead-in counterbore d_C = 1.05 d1 |
|---|---|---|---|---|
| 2.0 | 1.40 | 1.60 | 4.0 | 2.10 |
| 2.5 | 1.75 | 2.00 | 5.0 | 2.63 |
| 3.0 | 2.10 | 2.40 | 6.0 | 3.15 |
| 4.0 | 2.80 | 3.20 | 8.0 | 4.20 |
| 5.0 | 3.50 | 4.00 | 10.0 | 5.25 |
| 6.0 | 4.20 | 4.80 | 12.0 | 6.30 |

  - Pilot: `d_h` = 0.7 to 0.8 x d1 (material dependent, EJOT PT). FAIL if outside this band. I chose 0.8 x d1 as the FDM default because layer interfaces split under hoop stress more easily than moulded plastic; this choice is mine (UNVERIFIED as an FDM-specific value). Hubs gives the equivalent guidance as 75 to 80 percent thread engagement.
  - Boss: FAIL if `d_T` < 2 x d1.
  - Lead-in counterbore: WARN if absent (`d_C` = 1.05 x d1 recommended).
  - Engagement: WARN if `L_e` < 2 x d1 (UNVERIFIED; EJOT shows engagement only as a diagram).
- **Source:**
  - EJOT, "EJOT PT" flyer 08.23: `dh = 0,7 to 0,8 x d1 (material depending)`; boss `dT = 2 x d1`; counterbore `dC = d1 x 1,05`. https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h54/h3c/9331729760286/EJOT-PT-Flyer-08.23-en.pdf (VERIFIED)
  - Hubs, "How to assemble 3D printed parts with threaded fasteners": pilot hole giving 75 to 80 percent thread engagement as a starting point. https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ (HANDBOOK)
  - **Headline confidence: VERIFIED** (the failing limits are EJOT's; the FDM default and engagement depth are guidance only).
- **Severity if violated:** Major. A split boss often goes unnoticed until the joint loosens.
- **Inputs needed:** Screw nominal diameter and type (thread-forming for plastics such as PT or Delta PT; a standard machine screw driven into plastic is outside EJOT's data and gets guidance only).
- **Measurable from CAD alone?** Yes.
- **Benchmark part:** Boss Ø6.0 with Ø2.4 pilot for a 3 mm PT screw, 6 mm deep: PASS. Boss Ø5.0: FAIL (< 6.0). Pilot Ø2.9: FAIL (> 0.8 x 3 = 2.4).

### MF-09 Mesh export faceting eats the fit
- **Group:** B
- **Failure prevented:** A fit that is correct in CAD is lost when the part is exported to STL or 3MF with a coarse chord tolerance: holes become polygons whose flats sit inside the true circle, so a shaft that should slide binds.
- **Check:** When the engine is given both the CAD and the exported mesh (or the export settings), for each fit pair from MF-01 compute the chord height `s` actually present (maximum distance from the true cylinder to the facet), or derive it from the segment count `n`: `s = r (1 - cos(pi / n))`. With vertices on the true surface, a hole's inscribed polygon has flats at radius `r - s`, so the worst-case loss of diametral clearance is `2 s_hole` (shaft faceting reduces the shaft and partly offsets this; the engine should take the worst case, which is a hole flat against a shaft vertex). Report effective clearance `c_d,eff = c_d - 2 s_hole`, then re-run MF-01 with it.
- **Limit:** FAIL if `c_d,eff` falls outside the MF-01 band that `c_d` passed. Advisory for fit features: `2 s` <= 0.25 x the MF-01 band width, which for a slip fit (band 0.20 mm diametral) means `s` <= 0.025 mm (UNVERIFIED margin, my engineering choice). Typical defaults: Markforged recommends 0.1 mm chord and 1 degree angle as a general start, which on its own costs up to 0.2 mm diametral, the whole of a slip fit; PADT uses 0.001 in (0.025 mm) as its starting point.
- **Source:**
  - PADT, "STL File Tolerance: A Short Explanation of Faceting and Chord Height": chord height is the maximum distance from the actual surface to the facet face; 0.001 in works well as a start. https://www.padtinc.com/2012/11/13/stl-file-tolerance-a-short-explanation-of-faceting-and-chord-height/ (HANDBOOK)
  - Markforged, "How to create high quality STL files for 3D prints": chordal deviation 0.1 mm, angular deviation 1 degree as starting settings. https://markforged.com/resources/blog/how-to-create-high-quality-stl-files-for-3d-prints (HANDBOOK)
  - The sagitta relation `s = r (1 - cos(pi / n))` is plane geometry, not a published limit.
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major. The failure is invisible in CAD and blamed on the printer.
- **Inputs needed:** The exported mesh or the export chord tolerance; otherwise NOT ASSESSED.
- **Measurable from CAD alone?** No; needs the mesh or export settings as well.
- **Benchmark part:** 608 slip pocket Ø22.20 (c_d = +0.20) exported with `s` = 0.10 mm (about 23 segments): `c_d,eff` = 0.00, FAIL. Same pocket exported with `s` = 0.01 mm: `c_d,eff` = +0.18, PASS.

### MF-10 Tool access and assembly order
- **Group:** C (assembly)
- **Failure prevented:** A screw that cannot be reached with any real hex key or socket once the parts are together; a bearing, nut or insert that cannot be put in because another feature blocks its path; an assembly that only goes together if a part is printed inside another.
- **Check:**
  1. **Insertion path:** for each bought-in part (screw, nut, insert, bearing, magnet) and each printed part, using the declared assembly sequence, sweep the part along its insertion axis from outside the assembly to its seat (re-use the engine's existing motion sweep). Report any collision.
  2. **Hex key access (socket head screws):** after the screw is seated, check that at least one usable key mode is clear:
     - Mode A, short arm in socket: a straight free cylinder coaxial with the screw, diameter >= hex size `s` across corners plus 1 mm, from the socket to at least `l2` above it, and a swing sector of at least 60 degrees at that height with radius `l1`.
     - Mode B, long arm in socket (or a straight driver): a straight free cylinder coaxial with the screw, diameter >= driver shank (default `s` across corners plus 1 mm; 1/4 in hex bit drivers need about 12 mm, UNVERIFIED), length at least `l1`, ending outside the assembly envelope.
  3. **Socket access (nuts):** a straight free cylinder coaxial with the nut, diameter >= `d1 max` + 1 mm, depth from the nut face to outside the assembly >= the needed socket reach (Type A socket length 26 mm; anything deeper needs a Type B long socket, 45 mm).
  4. **Captive features:** a nut or magnet that can only be placed by pausing the print (sealed cavity) is flagged as "print pause required", not as a failure.
- **Limit:**

| Screw | Hex key s (ISO 4762 socket) | Key long arm l1, standard series (ISO 2936) | Key short arm l2 | Nut AF | 1/4 in drive socket d1 max (ISO 2725-1) |
|---|---|---|---|---|---|
| M2 | 1.5 | 46.5 | 15.5 | 4.0 | 6.9 (4 mm socket) |
| M2.5 | 2.0 | 52 | 18 | 5.0 | 8.2 |
| M3 | 2.5 | 58.5 | 20.5 | 5.5 | 8.8 |
| M4 | 3.0 | 66 | 23 | 7.0 | 11.0 |
| M5 | 4.0 | 74 | 29 | 8.0 | 12.2 |
| M6 | 5.0 | 85 | 33 | 10.0 | 14.7 |
| M8 | 6.0 | 96 | 38 | 13.0 | 18.5 |

  - FAIL if no insertion path exists, or no key mode or socket envelope is clear. The tool dimensions are VERIFIED; the 1 mm envelope margin and the 60 degree swing are my choices (UNVERIFIED as numbers; 60 degrees is the angle between hex flats, the minimum swing to re-engage a plain L-key).
- **Source:**
  - ISO 2936:2014 Table 1, hexagon socket screw keys, nominal size, l1 standard, long and extra-long, l2 (public sample, iTeh). https://cdn.standards.iteh.ai/samples/60231/7332b2e7eb6c448b9f8ca6c6ed518206/ISO-2936-2014.pdf (VERIFIED)
  - ISO 2725-1:2017 Table 1, square drive 6.3 mm sockets, d1 max, d2 max, length Type A and Type B (public sample, iTeh). https://cdn.standards.iteh.ai/samples/69305/bbec890142bc41238d9571bfd02fb1a7/ISO-2725-1-2017.pdf (VERIFIED)
  - MISUMI socket head cap screw dimensions for hex size per screw (see MF-02). (VERIFIED)
  - **Headline confidence: VERIFIED** (tool envelopes; margins guidance only).
- **Severity if violated:** Critical for insertion path (assembly impossible as designed); Major for tool access (needs a special tool or a redesign).
- **Inputs needed:** Assembly sequence (otherwise insertion check runs part by part in the order supplied and says so); screw and nut sizes; for screwdrivers on pan or countersunk heads the user must supply the driver envelope, otherwise NOT ASSESSED.
- **Measurable from CAD alone?** Yes, given an assembly and sequence.
- **Benchmark part:** M3 socket head screw at the bottom of a Ø8 x 25 mm deep well: Mode B needs a clear line of 58.5 mm; well is open above so PASS. Same screw under an overhanging lid 10 mm above the head: Mode A needs 20.5 mm axial clearance, Mode B blocked, FAIL. M4 nut in a Ø10 recess: socket needs Ø12.0, FAIL.

### MF-11 Minimum printable features: walls, ribs, pins, text
- **Group:** A
- **Failure prevented:** Ribs and walls the slicer drops or prints as one wobbly line, pins that snap at the first load, text that prints as an unreadable blob.
- **Check:** On the part (not the generic wall check, which the engine already does), identify: ribs and bosses walls (thin protrusions), cylindrical pins (free-standing cylinders), and embossed or engraved text or logos (narrow raised or recessed strokes). Measure rib thickness, pin diameter, text stroke width, emboss height and engrave depth.
- **Limit (0.4 mm nozzle; scale stroke and wall limits with extrusion width `w`):**

| Feature | Fail below | Recommended | Source |
|---|---|---|---|
| Rib or wall thickness | 2 x w = 0.9 mm | 1.0 mm or a multiple of w | Prusa (2 perimeters 0.9 mm), UZH 1.0, Louisville > 0.9 |
| Pin diameter | 1.8 mm | >= 3.0 mm; >= 5 mm if loaded | Louisville > 1.8, UZH 3.0, Hubs (< 5 mm pins weak) |
| Text stroke width (emboss or engrave) | 0.9 mm | >= 1.0 mm | Louisville > 0.9 mm wide |
| Embossed height | 0.6 mm (UNVERIFIED) | 1.0 mm | UZH minimum embossed height 1.0 mm |
| Engraved depth | 0.4 mm, 2 layers (UNVERIFIED) | 0.6 mm | none found |
| Font size | 14 pt (guidance) | larger | UZH |
| Minimum feature size | 2.0 mm (guidance) | | UZH |

  - Sources range from 1.8 mm (Louisville) to 3.0 mm (UZH) for pins; I fail below 1.8 mm and warn below 3.0 mm.
  - Prusa: walls thinner than one perimeter, or between one and two perimeters, are not printable cleanly.
- **Source:**
  - Prusa, "Modeling with 3D printing in mind": 1 perimeter 0.45 mm, 2 perimeters 0.9 mm; walls thinner than one perimeter not printable. https://help.prusa3d.com/en/article/modeling-with-3d-printing-in-mind_164135/ (HANDBOOK)
  - University of Zurich AM, "Design Guideline FDM": walls 1.0 mm, embossed height 1.0 mm, font 14 pt, pin 3.0 mm, minimum feature 2.0 mm. https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf (HANDBOOK)
  - University of Louisville AMIST cheat sheet: wall > 0.9 mm, pins > Ø1.8 mm, text > 0.9 mm wide. https://louisville.edu/amist/amist-print-farm/design-rules-for-fff-3d-printing-cheat-sheet (HANDBOOK)
  - Hubs, "How to design parts for FDM 3D printing": pins under 5 mm diameter are weak; add a fillet or use a bought-in pin. https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/ (HANDBOOK)
  - **Headline confidence: HANDBOOK** (emboss and engrave fail limits UNVERIFIED and guidance only).
- **Severity if violated:** Minor for text; Major for pins and ribs that carry load.
- **Inputs needed:** Nozzle diameter (default 0.4).
- **Measurable from CAD alone?** Yes. Text detection may need the user to tag text bodies.
- **Benchmark part:** Plate with Ø3.0 pin: PASS; Ø1.5 pin: FAIL. Rib 1.2 mm: PASS; rib 0.6 mm: FAIL. Embossed label with 0.5 mm strokes: FAIL.

### MF-12 Cantilever snap fits
- **Group:** A
- **Failure prevented:** Clips that snap off the first time they are assembled, or that crack after a few openings, usually at the root where layers part.
- **Check:** For each cantilever tagged as a snap fit (or detected as a beam with a hook at its free end): measure beam length `l` (root to hook contact), root thickness `h`, tip thickness, width `b`, hook undercut `y` (the deflection needed to pass the hook), root fillet radius `r_f`, and the beam's axis relative to the build direction. Compute peak root strain:
  - Constant rectangular section: `epsilon = 1.5 h y / l^2` (equivalently `y = 0.67 epsilon l^2 / h`).
  - Thickness tapering linearly to h/2 at the tip: `epsilon = h y / (1.09 l^2)`.
  Compare with the permissible strain.
- **Limit:**
  - Permissible strain `epsilon_perm`:
    - semi-crystalline (PA, PP, POM, PE): up to the yield strain for one assembly;
    - amorphous (PLA, PETG, ABS, ASA, PC): about 0.7 x yield strain;
    - glass or carbon filled: about 0.5 x elongation at break;
    - multiply by 0.6 for parts opened and closed repeatedly;
    - multiply by 0.5 if the beam's length runs along Z (beam built standing up, root on a layer line).
  - Default for PLA, horizontal beam: yield strain 2.9 percent (Prusament PLA, horizontal specimens), so `epsilon_perm` = 2.0 percent for one assembly, 1.2 percent repeated, 1.0 / 0.6 percent if built along Z. Other materials: user supplies yield strain from the filament data sheet, otherwise NOT ASSESSED.
  - Geometry: root fillet `r_f` >= 0.5 x h; width b >= 5 mm (Hubs; stated for MJF, used here as guidance); assembled clearance around the hook 0.5 mm for FDM.
  - FAIL if `epsilon` > `epsilon_perm`. WARN if `r_f` < 0.5 h or beam along Z.
  - Do not use the 4 to 8 percent PLA "allowable strain" figures some web guides give; those are close to elongation at break, not a design limit.
- **Source:**
  - Bayer MaterialScience, "Snap-Fit Joints for Plastics: A Design Guide": permissible short-term strain Table 2 (for example PC 4 percent, PC/ABS 2.5 percent); "for frequent separation and rejoining, use about 60% of these values"; partially crystalline materials may be stressed almost to the yield point, amorphous up to about 70 percent of yield strain, glass-fibre compounds about half the elongation at break; worked example for the tapered beam uses the 1.09 coefficient. https://cdn.sparkfun.com/assets/home_page_posts/1/4/1/0/Plastic_Snap_fit_design.pdf (VERIFIED for factors and tapered coefficient; the constant-section table was not legible in the copy I opened)
  - Fictiv, "How to design snap fit components": `epsilon_max = 1.5 t Y / L^2` (with Q = 1 for simple cases); reduce allowable strain by 50 percent for cantilevers built along Z. https://www.fictiv.com/articles/how-to-design-snap-fit-components (VERIFIED for the formula; Z factor HANDBOOK)
  - Prusa Polymers, Prusament PLA technical sheet: strain at yield about 2.9 percent, horizontal specimens. https://cdn.shopify.com/s/files/1/1745/6181/files/PRUSA_PLA_TechSheet_ENG.pdf (VERIFIED, horizontal value only; the vertical values were not legible)
  - Hubs, "How to design snap-fit joints for 3D printing": root fillet at least 0.5 x base thickness; minimum width 5 mm; FDM clearance 0.5 mm; avoid cantilevers built in Z. https://hubs.com/knowledge-base/how-design-snap-fit-joints-3d-printing (HANDBOOK)
  - **Headline confidence: HANDBOOK** (formula and factors VERIFIED; the Z factor that can fail a part is HANDBOOK).
- **Severity if violated:** Major. The clip breaks on first assembly or soon after.
- **Inputs needed:** Material and its yield strain (PLA default available), print orientation, whether the joint is reopened.
- **Measurable from CAD alone?** Partly: geometry yes; permissible strain needs material data, and layer adhesion depends on print settings.
- **Benchmark part:** PLA clip, horizontal, constant section, l = 20, h = 1.5, y = 1.0: epsilon = 1.5 x 1.5 x 1.0 / 400 = 0.56 percent, PASS (< 2.0). Same clip with l = 8: epsilon = 3.5 percent, FAIL.

### MF-13 Fastener edge distance and spacing in printed plastic
- **Group:** C
- **Failure prevented:** Screw, insert and nut holes too close to an edge or to each other, so the ligament splits along the layers when tightened or loaded.
- **Check:** For each threaded feature (insert, self-tapping pilot, nut trap, printed thread), measure (a) the minimum distance from the hole surface to any free edge, and (b) the ligament between neighbouring threaded features. The engine's generic ligament check reports thickness; this rule supplies the hardware-specific limit.
- **Limit:**
  - Wall from a threaded hole to any free surface >= nominal fastener diameter d (Hubs: "the minimum wall thickness around a thread should match the diameter of the fastener"). So centre-to-edge distance >= 1.5 d for a hole of about d.
  - Heat-set inserts: use W from MF-03 when it is larger (it is smaller than d for M3 and up, so Hubs governs for a plain threaded hole and CNC Kitchen governs for an insert; I use the insert maker's W for inserts because it is the more specific source).
  - Self-tapping bosses: boss OD 2 d (MF-08).
  - Spacing between neighbouring threaded features: ligament >= the larger of the two required walls, so centre-to-centre >= (d_h1 + d_h2)/2 + max(wall1, wall2). For two M3 inserts: 4.0 + 1.6 = 5.6 mm minimum. (Derived from the above, HANDBOOK.)
- **Source:**
  - Hubs, "How to assemble 3D printed parts with threaded fasteners": minimum wall around a thread equals fastener diameter (M5 needs 5 mm). https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ (HANDBOOK)
  - CNC Kitchen insert table (MF-03). (VERIFIED)
  - EJOT PT boss (MF-08). (VERIFIED)
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major. Split ligaments usually appear at assembly torque.
- **Inputs needed:** Fastener type and size per hole.
- **Measurable from CAD alone?** Yes.
- **Benchmark part:** 8 mm thick bar with an M5 tapped hole (Ø4.2) whose centre is 8 mm from an edge: wall = 5.9 mm >= 5, PASS. Centre 5 mm from edge: wall 2.9 mm, FAIL.

### MF-14 Printed threads and gears
- **Group:** A
- **Failure prevented:** Modelled threads too fine to print, which jam or strip; gear teeth narrower than the extrusion, which print as rounded stubs and skip under load.
- **Check:**
  - Threads: detect modelled helical threads (or tagged threads); read nominal diameter and pitch; note axis orientation.
  - Gears: detect involute gears (or tagged); read module `m`, tooth count `z`, pressure angle, and the backlash in the declared mesh (centre distance against theoretical).
- **Limit:**
  - Printed threads: FAIL below M5 (pitch 0.8 mm) for FDM; recommend tapping, inserts or self-tapping screws below that. WARN if thread axis is horizontal (Core Electronics: print threaded holes vertically).
  - Gears, 0.4 mm nozzle: FAIL if `m` < 1.0; WARN if 1.0 <= `m` < 1.5 (light duty only); recommended 1.5 to 2.0. Scaling for other nozzles (UNVERIFIED): `m_min` = 2.5 x nozzle diameter.
  - Tooth count: WARN if `z` < 12 at 20 degree pressure angle (undercut); 12 to 14 minimum recommended.
  - Backlash: total meshing clearance 0.2 to 0.4 mm; WARN outside.
- **Source:**
  - Hubs, "How to assemble 3D printed parts with threaded fasteners": threads smaller than M5 printed via FDM should be avoided. https://www.hubs.com/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners/ (HANDBOOK)
  - University of Louisville AMIST cheat sheet: modelled threads > M5. https://louisville.edu/amist/amist-print-farm/design-rules-for-fff-3d-printing-cheat-sheet (HANDBOOK)
  - Core Electronics, "Designing FDM printed parts for manufacture": print threaded holes vertically. https://core-electronics.com.au/guides/designing-fdm-printed-parts-for-manufacture/ (HANDBOOK)
  - Sovol, "3D printing gears that actually work": module 1.5 to 2.0 ideal for a 0.4 mm nozzle, 1.0 practical lower range; 0.2 to 0.4 mm total meshing clearance; no fewer than 12 to 14 teeth at 20 degrees. https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips (HANDBOOK)
  - igus, "3D printed gears": module 0.5 to 3 for its SLS gears, so the FDM limit is process-driven, not a material limit. https://www.igus.com/info/3d-print-gears (HANDBOOK)
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major for load-carrying threads and gears; Minor for cosmetic caps.
- **Inputs needed:** Nozzle diameter; for gears, which gears mesh.
- **Measurable from CAD alone?** Yes if threads and gears are modelled or tagged; cosmetic threads carry no geometry and are NOT ASSESSED.
- **Benchmark part:** M8 x 1.25 printed bolt, vertical: PASS. M3 printed thread: FAIL. Spur gear m = 0.8, z = 20 for 0.4 mm nozzle: FAIL; m = 1.5, z = 20: PASS.

### MF-15 Press-fit hoop stress in the printed housing
- **Group:** A
- **Failure prevented:** A bearing, pin or bushing pressed into a printed boss splits the boss along a layer seam, often hours or days later as the plastic creeps.
- **Check:** For each MF-01 Press pair, take the diametral interference `delta_d` (modelled; plus the shrink allowance if `uncalibrated` and the hole is vertical, which increases interference), interface diameter `d`, housing outer diameter `d_o` (the smallest outer diameter around the pocket, taken from the minimum wall), and material moduli. Treat a steel bearing or pin as rigid relative to the plastic. Compute interface pressure and the hoop stress at the bore:
  - Rigid shaft in plastic hub: `p = (delta_d / d) x E_hub / [ (d_o^2 + d^2) / (d_o^2 - d^2) + nu_hub ]`
  - General (different materials): `delta_r = p R / E_c [ (r_o^2 + R^2)/(r_o^2 - R^2) + nu_c ] + p R / E_s [ (R^2 + r_i^2)/(R^2 - r_i^2) - nu_s ]` solved for p.
  - Hoop stress at the hub bore: `sigma_t = p (d_o^2 + d^2) / (d_o^2 - d^2)` (tension).
- **Limit:** FAIL if `sigma_t` > `sigma_y,XY` / SF, where `sigma_y,XY` is the filament's XY tensile yield (PLA default 50 MPa from the Prusament sheet) and SF defaults to 1.0 for the fail limit. Advisory: SF = 2 for parts that must hold for months, because hoop stress acts across layer lines in a vertical-axis pocket and plastics creep under sustained stress (UNVERIFIED factor). Default PLA E = 2.2 GPa, nu = 0.35 (nu UNVERIFIED).
- **Source:**
  - Engineers Edge, "Thick wall cylinder press or shrink fit": interference relation for collar and shaft of different materials; same-material and solid-shaft forms. https://host.engineersedge.com/calculators/thick_wall_cylinder_press_or_shrink_15641.htm (HANDBOOK)
  - Open Exam Prep, PE Mechanical study guide, "Thermal stresses and interference fits": hub hoop stress `sigma_t = p (d_o^2 + d^2)/(d_o^2 - d^2)`, maximum at the inner bore. https://open-exam-prep.com/study-guides/pe-mechanical-machine/mechanics-stability-multiaxial/thermal-stresses-interference (HANDBOOK)
  - Prusament PLA technical sheet: XY yield about 50.8 MPa, modulus about 2.2 GPa (horizontal). https://cdn.shopify.com/s/files/1/1745/6181/files/PRUSA_PLA_TechSheet_ENG.pdf (VERIFIED)
  - Note: the rigid-shaft form is my rearrangement of the Engineers Edge relation with the shaft term set to zero.
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Critical. A cracked bearing housing releases the shaft under load, and failure is delayed so it escapes inspection.
- **Inputs needed:** Material (yield, modulus); shaft or bearing material (steel assumed rigid); printer state.
- **Measurable from CAD alone?** Partly; needs material data, and real interference depends on calibration.
- **Benchmark part:** PLA housing, 608 pocket Ø21.90 (delta_d = 0.10), d_o = 30: geometry factor (900 + 484)/(900 - 484) = 3.33; p = (0.10/22) x 2200 / (3.33 + 0.35) = 2.7 MPa; sigma_t = 9.0 MPa, PASS. Same pocket with d_o = 24: factor (576 + 484)/(576 - 484) = 11.5; p = 0.85 MPa; sigma_t = 9.7 MPa, PASS (with a rigid insert the hoop stress barely depends on wall thickness; thin walls fail through MF-13 and the generic wall check instead). Pocket Ø21.70 (delta_d = 0.30), d_o = 24: sigma_t = 29 MPa, PASS at SF 1, WARN at advisory SF 2. Interference 0.6 mm: sigma_t = 58 MPa, FAIL (> 50 MPa).

### MF-16 Bearing stress under screw heads and need for washers
- **Group:** C
- **Failure prevented:** Screw heads or nuts sink into the printed surface, the plastic creeps, the joint loses its clamp and works loose.
- **Check:** For each screw head or nut bearing directly on printed plastic: compute the bearing annulus `A = pi/4 (d_w^2 - d_h^2)` where `d_w` is head diameter (dk, or washer OD if a washer is modelled) and `d_h` the clearance hole. Estimate clamp force from tightening torque `T` with the short-form torque relation `F = T / (K d)`, K = 0.2 (UNVERIFIED default). Compute `p = F / A`. Also check whether a washer, flanged screw or compression limiter is present; a compression limiter should be equal to or slightly shorter than the plastic it passes through.
- **Limit:**
  - FAIL (guidance only, UNVERIFIED) if `p` > 0.5 x compressive yield of the plastic. No open source gives an FDM-specific limit.
  - WARN if no washer is modelled under a head bearing on plastic when `d_h` is ISO 273 coarse or larger, or when the joint is to be re-tightened. Suggested washers (ISO 7089): M2 5.0 OD x 0.3, M2.5 6.0 x 0.5, M3 7.0 x 0.5, M4 9.0 x 0.8, M5 10.0 x 1.0, M6 12.0 x 1.6, M8 16.0 x 1.6.
  - Compression limiter length <= host plastic thickness (VERIFIED from SPIROL, guidance on presence only).
- **Source:**
  - SPIROL, "How to ensure bolted joint integrity" (white paper): compression limiters maintain clamp load by eliminating plastic creep; limiter length equal to or slightly less than host thickness; bearing surface under the head must extend over the limiter; washers acceptable for low-volume or non-serviced parts. https://www.spirol.com/resources/white-papers/how-to-ensure-bolted-joint-integrity/ (HANDBOOK)
  - Westfield Fasteners, "Washer ISO 7089 M" dimensions. https://westfieldfasteners.co.uk/Standards/Washer-ISO7089-M.pdf (VERIFIED)
  - The 0.5 x compressive yield limit and K = 0.2 are mine; a peer-reviewed study on compressive stress limits for tightened plastic parts exists (PMC11819977) but I could not open it.
  - **Headline confidence: UNVERIFIED** (the numeric pressure limit). This rule can never fail a part.
- **Severity if violated:** Major (as guidance). Lost clamp is a common cause of rattling fixtures.
- **Inputs needed:** Tightening torque (otherwise only the washer presence check runs), material compressive yield.
- **Measurable from CAD alone?** Partly; washer presence and areas yes, clamp force no.
- **Benchmark part:** M4 socket head (dk 7.0) on PLA over a Ø4.5 hole, T = 1.0 N m: F = 1.0 / (0.2 x 0.004) = 1250 N; A = pi/4 (49 - 20.25) = 22.6 mm^2; p = 55 MPa, WARN (above 0.5 x about 50 MPa). Same with a Ø9.0 washer: A = 47.7 mm^2, p = 26 MPa, PASS.

### MF-17 Tolerance stack-up
- **Group:** B
- **Failure prevented:** Every part is "in tolerance" but the assembly will not close, the shaft line is off, or the clearance at the end of a chain is negative.
- **Check:** For each declared functional dimension (a gap, alignment or clearance that the user names, for example "lid to base gap" or "gear centre distance"), build the dimension chain through the assembly from CAD mates. For each contributing feature i, take sensitivity `a_i` (+1 or -1 for a simple linear chain) and tolerance `T_i`. Compute:
  - Worst case: `T_WC = sum |a_i| T_i`
  - Root-sum-square: `T_RSS = sqrt( sum a_i^2 T_i^2 )`
  Report the nominal gap, the worst-case range and the RSS range.
- **Limit:**
  - Default per-feature tolerance `T_i` (FDM, per dimension): `uncalibrated` desktop: `T_i = max(0.5 mm, 0.005 x L_i)`; `calibrated`: `T_i = max(0.2 mm, 0.0015 x L_i)` (the published industrial FDM figure, used as the best a well-tuned printer achieves).
  - FAIL if the worst-case gap range includes zero or negative where the user declares the gap must stay open (or must stay closed for an interference). WARN if only the RSS range is clear and the chain has fewer than 4 contributors (RSS assumes independent, centred, normally distributed dimensions with T = 3 sigma, which a handful of hobby prints rarely meets).
  - Shrinkage of 0.2 to 1 percent by material is a systematic error, not random; it is not reduced by RSS. If the user declares uncompensated shrinkage, add it to every contributor in the same direction.
- **Source:**
  - Fritz Scholz, "Tolerance Stack Analysis Methods: A Critical Review", Boeing Information and Support Services, 1995: arithmetic `T = sum |a_i| T_i`; RSS `T = sqrt(sum a_i^2 T_i^2)`; RSS assumptions independence, centring, normality, `sigma_i = T_i / 3`. https://faculty.washington.edu/fscholz/DATAFILES498B2008/TOLSTACK.pdf (VERIFIED)
  - Hubs, "Dimensional accuracy of 3D printed parts": FDM desktop ± 0.5 percent, lower limit ± 0.5 mm; industrial ± 0.15 percent, lower limit ± 0.2 mm; shrinkage typically 0.2 to 1 percent by material. https://www.hubs.com/knowledge-base/dimensional-accuracy-3d-printed-parts/ (HANDBOOK)
  - Prusa reports its printers accurate to at least 0.2 mm, consistent with the calibrated default. (HANDBOOK)
  - **Headline confidence: HANDBOOK** (method VERIFIED, FDM tolerances HANDBOOK).
- **Severity if violated:** Major. The assembly does not go together or a mechanism binds.
- **Inputs needed:** Which gaps matter (otherwise NOT ASSESSED; the engine must not invent functional dimensions); printer state; optional user tolerances per feature.
- **Measurable from CAD alone?** Partly; chains from CAD, tolerances from the defaults or the user.
- **Benchmark part:** Box: base inner length 100.0, lid lip outer length 99.0, nominal gap 1.0 mm, two contributors. Uncalibrated: T = 0.5 each, worst case ± 1.0, range 0.0 to 2.0, FAIL (touches zero). Calibrated: T = max(0.2, 0.15) = 0.2 each, worst case ± 0.4, range 0.6 to 1.4, PASS.

### MF-18 Living hinges and flexures
- **Group:** A
- **Failure prevented:** Printed living hinges in brittle material, or built with the fold along a layer line, crack after a few cycles or on the first bend.
- **Check:** For each tagged living hinge or flexure: measure minimum thickness `t_h`, hinge land length along the bend `L_h`, number of layers or extrusion widths across the thickness, material, and the orientation of the fold line relative to layers.
- **Limit:**
  - Thickness: 0.4 to 0.6 mm and at least two layers (Hubs, FDM). FAIL below 0.4 mm or below two layers/lines; WARN above 0.8 mm (stiff, high strain).
  - Material: Nylon, PP or TPU (or a flexible material in a multi-material print). WARN for PETG; FAIL for PLA and filled materials as a hinge (guidance: Hubs names nylon 12 and flexibles only).
  - Orientation: build so each layer contains a full cross-section across the fold (layers stacked along the hinge axis), which often means building the part on edge. FAIL if the fold line lies in a layer interface (fold axis parallel to the build plate and the thin section made of stacked layers).
  - Land length: >= 1.3 mm for a 90 degree bend, >= 3.8 mm for 180 degrees (Protolabs, SLS nylon, used here as guidance for FDM); Hubs gives a 5 mm minimum for SLS.
- **Source:**
  - Hubs, "How to design living hinges for 3D printing": FDM 0.4 to 0.6 mm thick, minimum two layers, nylon 12 or flexible material, build the hinge width layer by layer (often vertical); SLS 0.3 to 0.8 mm thick, minimum 5 mm long. https://www.hubs.com/knowledge-base/how-design-living-hinges-3d-printing/ (HANDBOOK)
  - Protolabs, "How to design 3D printed living hinges": SLS nylon 0.020 to 0.040 in thick; minimum length 0.050 in for 90 degrees, 0.150 in for 180 degrees. https://www.protolabs.com/resources/blog/how-to-design-3d-printed-living-hinges/ (HANDBOOK)
  - **Headline confidence: HANDBOOK.**
- **Severity if violated:** Major (hinge breaks in use).
- **Inputs needed:** Material, print orientation, expected bend angle and cycles.
- **Measurable from CAD alone?** Partly; cycle life cannot be judged.
- **Benchmark part:** Nylon box with 0.5 mm x 4 mm hinge, built on edge: PASS. Same in PLA: FAIL (material). Same in nylon built flat with the hinge as a 0.5 mm stack of layers across the fold: FAIL (orientation).

---

## Not testable by this engine
Report these as NOT ASSESSED rather than implying coverage:
- **Actual printed dimensions.** Every fit verdict assumes the printer reproduces CAD within the declared tolerance. Only a printed coupon measured with calipers or a gauge pin proves a press fit, insert hole or bearing seat.
- **Slicer settings that change geometry:** hole compensation, XY size compensation, elephant foot compensation, seam position, arc fitting, variable layer height. The engine sees CAD, not G-code.
- **Layer adhesion strength.** Depends on temperature, cooling, speed and moisture in the filament; it governs snap-fit, boss-split and hinge failures more than geometry does.
- **Heat-set insert installation quality:** temperature, depth control, perpendicularity, plastic pushed into the thread.
- **Creep and relaxation over time** of press fits, clamped joints and snap-fit retention, and the effect of service temperature (PLA softens around 55 to 60 degrees C).
- **Thread-forming torque, strip torque and pull-out force** for screws and inserts; these need test data for the exact filament and settings.
- **Snap-fit and living hinge cycle life.**
- **Bearing internal clearance, preload and running life** in a printed housing; ring distortion from a printed press fit.
- **Gear wear, noise and load capacity.**
- **Magnet strength and pull force; demagnetisation from heat.**
- **Whether a human can physically reach and turn a tool** in tight space (hand and knuckle clearance, visibility); the engine checks tool envelopes only.
- **Screwdriver envelopes** for pan, button and countersunk heads unless the user supplies them.
- **Correct hardware actually used:** a DIN 934 nut versus ISO 4032, a different insert brand, a bearing from a different series with the same OD.

## Top five
1. **MF-01 Fit clearance by fit type (with hole shrinkage).** The most common functional failure; the engine already measures the clearance, it only needs the bands.
2. **MF-03 Heat-set insert boss.** Inserts are on nearly every functional enclosure and jig; a verified manufacturer table gives hard pass/fail values.
3. **MF-02 Clearance holes and counterbores.** Cheap to implement from ISO 273 and the socket head table; catches binding screws and proud heads.
4. **MF-07 Ball bearing and magnet pockets.** Turns "a 22.1 mm hole" into "a 608 slip pocket with a shoulder that hits the seal", which no generic check can say.
5. **MF-09 Mesh export faceting.** Invisible in CAD and blamed on the printer; a simple geometric check the engine can run whenever it holds both CAD and mesh.

## Hardware tables in this sheet
- MF-01 Fit clearance bands by fit type (0.4 mm nozzle)
- MF-02 ISO 273 clearance holes with socket head cap screw heads and counterbores (M2 to M8)
- MF-03 Heat-set insert seats (CNC Kitchen, M2 to M6)
- MF-06 Hex nut traps (ISO 4032, M2 to M8)
- MF-07 Ball bearing pockets and abutments (623, 624, 625, 626, 688, 608, 6000 to 6003) plus magnet pocket rule
- MF-08 Self-tapping (thread-forming) screw bosses (EJOT PT, 2 to 6 mm)
- MF-10 Tool envelopes: hex keys (ISO 2936) and 1/4 in drive sockets (ISO 2725-1) per screw size
- MF-11 Minimum printable features (walls, ribs, pins, text)
- MF-12 Snap-fit permissible strain factors and PLA default
- MF-16 Plain washers (ISO 7089, M2 to M8)
- MF-17 Default per-feature FDM tolerances for stack-up

## Confidence summary
- 18 rules. Headline confidence: VERIFIED 4 (MF-02, MF-03, MF-08, MF-10); HANDBOOK 13; UNVERIFIED 1 (MF-16).
