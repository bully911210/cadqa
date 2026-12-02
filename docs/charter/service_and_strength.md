# Rule sheet: service conditions and as-printed strength of FDM/FFF thermoplastic parts

## Header
- **Discipline:** Service conditions (temperature, time under load, cyclic load, UV, moisture, chemicals, impact) and strength as actually printed (anisotropy, perimeters and infill, knock-down factors, stress raisers, seams, layer time, safety factors) for FDM/FFF printed thermoplastic parts.
- **Author persona:** Senior polymer and additive manufacturing engineer, 20 years specifying printed PLA, PETG, ABS, ASA, PA6/PA12, PC, TPU and carbon-fibre filled grades for real service, and investigating the ones that failed in use.
- **Scope:** Load-bearing FDM/FFF parts in PLA, PETG, ABS, ASA, PA12 (neat and carbon-fibre filled), PC and TPU 95A. Covers what the engine must add on top of its current linear static orthotropic FEA so that a part is judged at its as-printed strength and against its declared duty: operating temperature, sustained load duration, cycle count, outdoor use, humidity or immersion, declared chemicals, impact.
- **Out of scope:** Resin (SLA/DLP), powder bed (SLS/MJF) and metal AM; PA6 and PA66 (moisture effects too large for the defaults here, report NOT ASSESSED); food contact, medical and biocompatibility; flammability; electrical ratings; fracture of TPU at large strain (the engine's linear model is not valid for elastomers, so TPU strength rules report guidance only); rotating and pressure parts (separate sheet).

### How the engine should use this sheet
1. Every strength check uses the **design strength** of SS-08, never a raw data-sheet value. Direction matters: in-layer (XY) and interlayer (Z) design strengths are separate.
2. Every strength check is run three times if the duty declares it: short-term static (SS-09 safety factor), sustained (SS-03 creep fraction) and cyclic (SS-10 fatigue fraction). The governing (lowest) margin is reported.
3. Temperature first: if the declared service temperature exceeds SS-02, the part fails before any stress check. Otherwise stiffness and strengths are derated per SS-13.
4. If the G-code shows less than 100 % infill, the engine must use the shell-plus-core model of SS-04, not the solid part.
5. Labels: VERIFIED (I read the number in the source), HANDBOOK (published design-guide value, source opened), UNVERIFIED (no source, or my engineering judgement). An UNVERIFIED limit is guidance only and can never fail a part. Where one rule mixes labels, each item is labelled.

### Default material table (shared by all rules)
Data-sheet columns are copied from the sources named. "Default" columns are my conservative choices, with reasoning in the rule that uses them. Temperatures in °C, strengths in MPa.

| Material | Tg | HDT 0.45 MPa | HDT 1.8 MPa | Printed XY strength (TDS) | Z/XY on TDS | Z/XY measured on real printers | **Default Z/XY r_Z** | **Max continuous service, loaded** | **Creep fraction k_c (non-critical / critical)** | **Fatigue fraction k_f (10^6 cycles)** |
|---|---|---|---|---|---|---|---|---|---|---|
| PLA | 55 to 60 (Prusament) | 55 (Prusament) | n/a | 50.8 horizontal, 59.3 on edge (Prusament) | 0.63 to 0.74 | 0.55 (CNC Kitchen hooks) | **0.55** | **40** | **0.15 / 0.075** | **0.10** (VERIFIED design value) |
| PETG | 81 (Polymaker) | 68 (Prusament), 78 (Polymaker) | 75 (Polymaker) | 47 (Prusament), 50.8 (Polymaker) | 0.60 to 0.84 | 0.46 (CNC Kitchen hooks) | **0.45** | **50** | **0.10 / 0.05** | 0.10 (UNVERIFIED) |
| ABS | 101 (Polymaker) | 100 | 98 | 33.4 (Polymaker); 39 flat ref. (CNC Kitchen) | 0.89 | 0.54 open, 0.59 passive, 0.74 at 65 °C chamber (CNC Kitchen) | **0.55** open; 0.70 if chamber ≥ 60 °C | **75** | **0.15 / 0.075** | 0.10 (UNVERIFIED) |
| ASA | 97.8 (Polymaker) | 102.6 | 100.2 | 43.8 (Polymaker) | 0.73 (printed at 70 °C environment) | 0.29 open, about 0.35 in a ~30 °C enclosure (CNC Kitchen) | **0.30** open; 0.60 if chamber ≥ 60 °C | **80** | **0.15 / 0.075** | **0.25** (VERIFIED, median) |
| PA12 (neat) | 34 (Stratasys FDM Nylon 12) | 94.7 XY, 91.9 ZX | 84.3 XY, 75.3 ZX | 49.3 yield XZ (Stratasys) | 0.85 (ZX/XZ yield) | 0.58 to 0.60 (Polymaker PA12-CF TDS) | **0.60** | **55** | **0.10 / 0.05** | **0.17** (VERIFIED, median) |
| PA12-CF | 108 (Polymaker PolyMide PA12-CF) | 131 | 105 | 71.6 dry, 73.4 wet (Polymaker) | 0.58 to 0.60 | n/a | **0.55** | **85** | **0.15 / 0.075** | 0.17 (UNVERIFIED, borrowed from neat PA12) |
| PC | 113 (Polymaker) | 111 | 107 | 69.1 (Polymaker) | 0.76 | 0.65 open, 0.72 passive, 0.77 at 65 °C (CNC Kitchen, PC Blend) | **0.65** open; 0.75 if chamber ≥ 60 °C | **85** | **0.15 / 0.075** | **0.07** (VERIFIED, median) |
| TPU 95A | not given | 50.3 (UltiMaker) | not given | 29.6 (Bambu), 23.7 (UltiMaker) | 0.78 (Bambu) | 0.27 (UltiMaker, 6.4 vs 23.7) | **0.30** | **35** | NOT ASSESSED (strain-based, elastomer) | NOT ASSESSED |

Moduli used by SS-13 (E at 23 °C, as printed): PLA 2200 MPa (Prusament), PETG 1500 MPa (Prusament), ABS 2247 MPa (Polymaker), ASA 2379 MPa (Polymaker), PA12 1510 MPa XZ / 1250 MPa ZX (Stratasys), PA12-CF 3304 MPa dry (Polymaker), PC 2497 MPa XY / 2371 MPa Z (Polymaker), TPU 67 MPa XY / 56 MPa Z (UltiMaker).

Sources for the table (all opened): Prusament PLA tech sheet https://cdn.shopify.com/s/files/1/1745/6181/files/PRUSA_PLA_TechSheet_ENG.pdf ; Prusament PETG tech sheet https://cdn.shopify.com/s/files/1/1745/6181/files/PETG_TechSheet_ENG.pdf (both read by OCR of the PDF, the embedded text layer is corrupt) ; Polymaker PolyLite ASA TDS V5.1 https://cdn.shopify.com/s/files/1/0603/6609/files/PolyLite_ASA_TDS_V5.1.pdf ; Polymaker PolyLite ABS TDS V5.6 https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_PolyLite-ABS_V5.6_2025-12-30_EN.pdf ; Polymaker PolyLite PETG https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/petg-pet/polylite-tm-petg.md ; Polymaker PolyLite PC TDS V5.4 https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_PC_TDS_EN_V5.4.pdf ; Polymaker PolyMide PA12-CF TDS V5.1 https://cdn.shopify.com/s/files/1/0603/6609/files/PolyMide_PA12_CF_TDS_V5.1.pdf ; Stratasys FDM Nylon 12 MDS https://prod-cms.stratasys.com/siteassets/materials/materials-catalog/fdm-materials/nylon-12/mds_fdm_nylon-12_0921a.pdf ; Bambu TPU 95A TDS https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf ; UltiMaker TPU 95A TDS https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf ; CNC Kitchen, Comparing PLA, PETG and ASA https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament ; CNC Kitchen, Does a heated chamber make your 3D prints stronger https://www.cnckitchen.com/blog/does-a-heated-chamber-make-your-3d-prints-stronger . The test standards named in these sheets are ISO 527 (tensile), ISO 75 (HDT), ISO 179 (Charpy), ISO 11357 (DSC); I did not open the standards themselves.

Note on scatter: the Z/XY ratio on manufacturer data sheets (0.60 to 0.89) is measured on specimens printed in ideal conditions, often with a heated environment (Polymaker ASA at 70 °C, PC at 90 °C, Polymaker PA12-CF annealed and dried). Real printers in an open room give 0.27 to 0.55. TPU spans 0.27 to 0.78 between two vendors. The defaults sit at the low end of the measured range on purpose.

---

## Rules

### SS-01 Interlayer tension and shear (Z direction)
- **Failure prevented:** The part splits cleanly along a layer line: hooks, brackets, clips and bosses printed so that the main tensile or bending stress pulls layers apart. This is the most common structural failure of printed parts.
- **Check:** In the build frame (Z = build direction from the G-code), at every element: (a) interlayer normal stress sigma_zz (tension only); (b) interlayer shear tau_int = sqrt(tau_xz^2 + tau_yz^2). Use the design Z strength sigma_Z,d = r_Z x sigma_XY,d (SS-08). Report the location and the ratio. Also report the orientation that would minimise peak sigma_zz (the engine can re-run with the part rotated) as advice.
- **Limit:** sigma_zz <= sigma_Z,d / SF and tau_int <= 0.5 x sigma_Z,d / SF, with SF from SS-09 (or k_c, k_f for sustained and cyclic duty). r_Z default from the table; raise to the "chamber" value only if the user declares a heated chamber of at least 60 °C. Combined (guidance only): (sigma_zz / sigma_Z,d)^2 + (tau_int / (0.5 sigma_Z,d))^2 <= 1 / SF^2.
- **Source:** Z/XY ratios from the data sheets and CNC Kitchen tests listed under the material table, VERIFIED (PLA hook vertical 40 kg vs flat 73 kg = 55 %; ASA 29 %; PETG 46 %; ABS 21 MPa open vs 39 MPa flat; PC Blend 65 % open, 77 % at 65 °C; UltiMaker TPU Z 6.4 vs XY 23.7 MPa). Shear strength taken as half the tensile strength: Ticona, Designing With Plastic: The Fundamentals, section 7.3.1, https://res.cloudinary.com/engineering-com/image/upload/v1639229518/tips/Designing_With_Plastics_-_Ticona_Brochure_vghwzt.pdf, HANDBOOK (written for moulded parts; applying it to the interlayer plane is my extension). Quadratic interaction: UNVERIFIED. Overall: **VERIFIED** for the tension limit.
- **Severity if violated:** Critical. Interlayer failure is brittle (Prusament PLA Z elongation at yield 1.9 % vs 2.9 % XY; Polymaker ASA Z elongation at break 1.65 % vs 6.7 %) and gives no warning.
- **Inputs needed:** material, build orientation (from G-code), load case, chamber temperature (optional). Without build orientation: NOT ASSESSED.
- **Measurable from CAD alone?** Partly. Needs the G-code orientation and the load case; the engine already has both.
- **Benchmark part:** PLA bar 10 x 10 mm section, 60 mm long, axial tension. sigma_XY,d = 0.85 x 50.8 = 43.2 MPa, sigma_Z,d = 0.55 x 43.2 = 23.7 MPa, SF 2.0 gives 11.9 MPa. Printed upright (Z along the bar): 1000 N (10 MPa) PASS, 1500 N (15 MPa) FAIL. Same bar printed flat at 1500 N: XY allowable 21.6 MPa, PASS.

### SS-02 Service temperature ceiling (HDT and Tg)
- **Failure prevented:** The part sags, warps or lets go when it gets warm: PLA in a car, near a motor, in sun behind glass, next to a heater or hotend.
- **Check:** Compare the declared maximum service temperature T_max (part temperature, not air, if known) with the material ceiling. Two ceilings: loaded (any stress above self-weight) and unloaded (shape retention only).
- **Limit:** Loaded ceiling T_L = min(HDT_1.8 - 20 °C, HDT_0.45 - 15 °C, Tg - 15 °C for amorphous materials). Unloaded ceiling T_U = HDT_0.45 - 5 °C. Use the lowest HDT published by any opened source and round T_L down to the nearest 5 °C. Defaults: PLA T_L 40 / T_U 50; PETG 50 / 63; ABS 75 / 95; ASA 80 / 97; PA12 55 / 86; PA12-CF 85 / 126; PC 85 / 106; TPU 35 / 45. Above T_L for a loaded part: FAIL. Between 23 °C and T_L: pass this rule, then apply SS-13 derating.
- **Source:** Tg and HDT values VERIFIED from the data sheets in the material table. Physical meaning of HDT: Ticona section 4.4 states the test is the temperature at which the flexural modulus has fallen to 35,200 psi (about 243 MPa) at 66 psi (0.45 MPa) load and 140,800 psi (about 971 MPa) at 264 psi (1.8 MPa), HANDBOOK (VERIFIED wording). So at HDT_0.45 a PLA part has roughly 243 / 2200 = 11 % of its room-temperature stiffness: HDT is a failure point, not a working temperature. Real loaded behaviour: CNC Kitchen oven test of loaded jigs, PLA starts to give at 60 °C, PETG at 80 °C, ASA softens at 110 °C, VERIFIED. The 15 to 20 °C margins are my judgement, UNVERIFIED; overall **HANDBOOK**.
- **Severity if violated:** Critical for loaded parts (gross deformation or collapse); Major for unloaded parts (distortion, loss of fit).
- **Inputs needed:** declared maximum service temperature, material. If no temperature is declared, assume 23 °C and print "temperature not declared" on the report.
- **Measurable from CAD alone?** No. Needs the duty spec.
- **Benchmark part:** PLA L-bracket carrying any load, declared 50 °C: FAIL (T_L 40 °C). Same at 35 °C: PASS. Same geometry in ASA at 50 °C: PASS. Unloaded PLA cover at 48 °C: PASS (T_U 50); at 55 °C: FAIL.

### SS-03 Sustained load: creep and creep rupture
- **Failure prevented:** A part that passes the short-term check stretches, sags or snaps after hours or weeks under a constant load: hanging hooks, shelf brackets, spring-loaded parts, pre-tensioned straps.
- **Check:** For each load case flagged as sustained (duration declared longer than 1 hour), take peak stress in the loaded direction (sigma_XY and sigma_zz separately) and compare with the creep allowable, derated for temperature by SS-13.
- **Limit:** sigma_sustained <= k_c x sigma_d(direction) x f_T, where sigma_d is the SS-08 design strength, f_T = E(T) / E(23 °C) from SS-13, and k_c from the material table: PLA, ABS, ASA, PC, PA12-CF 0.15 (non-critical) / 0.075 (critical); PETG and neat PA12 0.10 / 0.05. The safety factor is already inside k_c; do not apply SS-09 on top. TPU: NOT ASSESSED.
- **Source:** Ticona, Designing With Plastic, Table 7.01 "Design strength for preliminary part design": continuous loading 10 to 25 % of data-sheet strength (failure non-critical) and 5 to 10 % (failure critical), HANDBOOK (VERIFIED wording). Cross-check: k_c x 0.75 (design strength over filament strength for PLA, see SS-08) = 11 % and 5.6 % of data-sheet strength, inside Ticona's bands. Printed PLA evidence: Waseem et al., Multi-Response Optimization of Tensile Creep Behavior of PLA 3D Printed Parts, Polymers 12(12) 2962, 2020, doi 10.3390/polym12122962, full text opened via https://www.ebi.ac.uk/europepmc/webservices/rest/PMC7764475/fullTextXML : under a constant 15 MPa at 25 °C, printed PLA specimens ruptured in about 1 to 2.3 hours (optimised settings: 2.1 h measured), VERIFIED. PETG lower: preload loss under a bolt was 11.5 % for PETG vs 3.3 % for PLA in 7 days (SS-06 source), VERIFIED; neat PA12 lower because its Tg (34 °C, Stratasys) is near room temperature, VERIFIED value, reasoning mine. Material placement inside the Ticona band is my judgement, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Critical when the sustained load holds something up or holds something closed; Major otherwise.
- **Inputs needed:** load duration per load case, service temperature, failure consequence (critical or not). No duration: treat every load as short-term, print "sustained duty not declared".
- **Measurable from CAD alone?** No. Needs duty and the engine's FEA stress.
- **Benchmark part:** Flat-printed PLA strap 10 x 4 mm, axial sustained load, 23 °C, non-critical. Allowable 0.15 x 43.2 = 6.5 MPa. 200 N (5.0 MPa) PASS; 400 N (10 MPa) FAIL. Same strap in PETG: allowable 0.10 x 40.0 = 4.0 MPa, 200 N FAIL. (For scale: at 15 MPa printed PLA ruptured within about 2 hours in Waseem et al.)

### SS-04 Perimeter and infill aware strength and stiffness (do not model a sparse part as solid)
- **Failure prevented:** FEA on a solid body over-predicts stiffness and under-predicts surface stress of a part printed with 2 walls and 15 to 20 % infill, so a part that "passes" breaks or flexes far more than predicted.
- **Check:** From the G-code take perimeter count n_p, extrusion width w, top and bottom solid layer counts and layer height, infill density rho_i and pattern. Build a two-zone model: shell = solid material of thickness t_s = n_p x w on walls and (layers x layer height) on top and bottom skins; core = everything inside, with E_core = rho_i x E and sigma_core = rho_i x sigma_d for rho_i >= 0.40; for rho_i < 0.40 set sigma_core = 0 (core carries no stress for strength purposes) and keep E_core = rho_i x E for stiffness. Check stress in the shell against sigma_d and stress in the core against sigma_core. Also check top skins: at least 3 top layers.
- **Limit:** Same allowables as SS-01, SS-03, SS-09, SS-10 applied to the shell stresses of the two-zone model. Top solid layers >= 3 (Minor if fewer).
- **Source:** Prusa Knowledge Base, Layers and perimeters, https://help.prusa3d.com/en/article/layers-and-perimeters_1748 : "The strength of a model is mostly defined by the number of perimeters (not the infill)" and "we suggest at least 3 top layers", VERIFIED. Infill scaling: Analysis of the Impact of Cooling Lubricants on the Tensile Properties of FDM 3D Printed PLA and PLA+CF Materials, Polymers 16(15) 2228, 2024, https://mdpi.com/2073-4360/16/15/2228/html : PLA honeycomb tensile strength 22.49, 26.95, 35.54, 45.00 MPa at 40, 60, 80, 100 % infill (ratios 0.50, 0.60, 0.79, 1.0) and modulus 595 to 1051 MPa from 40 to 100 % (ratio 0.57 at 40 %), VERIFIED. A straight linear scaling with rho_i lies at or below every measured point, so it is conservative in the 40 to 100 % range. Below 40 % I found no data: the zero-strength core is my conservative choice, UNVERIFIED. CNC Kitchen, Gradient infill https://www.cnckitchen.com/blog/gradient-infill-for-3d-prints notes parts are loaded highest on the outside in bending, VERIFIED (qualitative). Overall **VERIFIED**.
- **Severity if violated:** Critical where the shell model shows a strength failure the solid model hid; Major for stiffness or deflection-limited parts.
- **Inputs needed:** G-code or slicer settings (the engine has them). Without them: run solid and label "solid assumption, infill unknown, NOT ASSESSED for sparse parts".
- **Measurable from CAD alone?** Partly. Needs slicer settings; the geometry of the two zones follows from CAD plus settings.
- **Benchmark part:** PLA cantilever 100 mm long, section 20 mm wide x 10 mm deep, tip load, 2 perimeters x 0.45 mm (0.9 mm), 4 top and 4 bottom layers x 0.2 mm (0.8 mm), 20 % infill. I_solid = 1666.7 mm^4; shell I = 1666.7 - (18.2 x 8.4^3 / 12) = 767.7 mm^4; core stiffness adds 0.2 x 898.9 = 179.8 mm^4, effective I = 947.5 mm^4. At 50 N the root stress is 15.0 MPa in the solid model (PASS against 21.6 MPa) but 26.4 MPa in the shell model: FAIL. At 35 N the shell stress is 18.5 MPa: PASS. Tip deflection is 1.76 times the solid prediction.

### SS-05 Stress concentration at corners, holes and layer steps
- **Failure prevented:** Cracks starting at sharp inside corners, at the root of bosses and ribs, at hole edges and at abrupt section changes, especially across layers.
- **Check:** At every re-entrant edge measure inside radius r and adjacent nominal wall t. Take the nominal stress there (from a coarse-mesh or section calculation) and multiply by K_t, or read the converged FEA peak if the edge is filleted and the mesh resolves it. For fillets whose curvature lies in the build direction (staircased by layers), treat r < 4 x layer height as sharp. For flat-printed ABS under static load only, the engine may use the Theory of Critical Distances point method: stress at L/2 = 2.05 mm from the notch root instead of the peak.
- **Limit:** K_t = 1.5 for r >= 0.5 t; K_t = 3.0 for r about 0.1 t; interpolate linearly between; K_t = 3.0 for r < 0.1 t or sharp. K_t x sigma_nominal must satisfy SS-01, SS-03, SS-09, SS-10. Minimum inside radius on stressed edges 0.5 mm (0.020 in); flag r < 0.5 t on any stressed edge as advice. Do not apply K_t for the layer grooves themselves on Z-loaded faces: that effect is already inside r_Z (SS-01).
- **Source:** Ticona, Designing With Plastic, section 8.10 and Fig 8.12: "inside corner radii should be equal to half of the nominal wall thickness", "a 0.020 in. radius is considered a minimum for parts subjected to stress", "With an inside radius equal to half of the nominal wall, a stress concentration of 1.5 is a reasonable assumption. For radii down to about 10% of the nominal wall, a stress concentration of 3.0 is a good first approximation", HANDBOOK (VERIFIED wording, moulded parts). Ng and Susmel, Notch static strength of additively manufactured ABS, Additive Manufacturing 34, 101212, 2020, https://eprints.whiterose.ac.uk/160440/1/ADDMA_2019_2196_Accepted%20Manuscript.pdf : flat-printed ABS showed very low notch sensitivity; TCD with L = 4.1 mm predicted static notch strength mostly within 20 %; not valid for vertically printed parts, VERIFIED. The 4 x layer height staircase rule is my judgement, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Major (Critical when the corner is loaded across layers or cyclically, where notch effects are not relieved).
- **Inputs needed:** CAD geometry, load case, layer height.
- **Measurable from CAD alone?** Yes for r, t and the flag; stress needs the load case.
- **Benchmark part:** PLA L-bracket, wall 4 mm, nominal bending stress at the inside corner 8 MPa, flat printed, allowable 21.6 MPa. r = 0.4 mm (0.1 t): K_t 3.0, 24 MPa, FAIL. r = 2.0 mm (0.5 t): K_t 1.5, 12 MPa, PASS.

### SS-06 Bolted joints: bearing stress and preload loss
- **Failure prevented:** Screws work loose, clamps slip, gaskets leak, because the plastic under the head creeps and the preload drains away, or the head crushes the plastic on assembly.
- **Check:** For each bolted joint: preload F = T / (K x d) with user torque T, K = 0.3 for dry steel unless given, d nominal diameter. Bearing area under head or washer A_b = pi/4 x (D_o^2 - D_i^2). Bearing stress sigma_b = F / A_b. Flag the material class and whether a metal compression limiter (sleeve, heat-set insert carrying the clamp load, or metal-to-metal stack) is modelled.
- **Limit:** sigma_b <= 0.8 x sigma_XY,d x f_T (crush on assembly). Preload retention: PETG, neat PA12 and TPU joints that must keep preload need a compression limiter (Major if absent). For PLA, ABS, ASA, PC expect a few percent loss per week at 23 °C (advice only). Above 23 °C the loss grows with temperature: any preloaded joint above T_L - 15 °C needs a compression limiter.
- **Source:** Amza et al., Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing Polymers, Polymers 13(23) 4132, 2021, doi 10.3390/polym13234132, full text opened via https://www.ebi.ac.uk/europepmc/webservices/rest/PMC8659210/fullTextXML : M6 screw, 5.07 N.m, K = 0.3, 12 / 7.5 mm washers; after 7 days the untightening torque fell 3.3 % on PLA and 11.5 % on PETG (21.3 % on UV-aged PETG); most deformation in the first hours, VERIFIED. The paper states a bearing area of 62.92 mm^2; my calculation from the washer sizes gives 68.9 mm^2; either way about 41 to 45 MPa bearing stress, near the PLA yield strength, so PLA survived high bearing stress with little loss while PETG lost substantially. The 0.8 crush factor and the temperature trigger are my judgement, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Major (Critical where the joint is structural or safety-related).
- **Inputs needed:** screw size, torque or preload, washer or head diameter, material, temperature.
- **Measurable from CAD alone?** Partly. Geometry yes; torque and duty from the user.
- **Benchmark part:** PLA plate 6 mm, M6 at 5.07 N.m: F = 2817 N. With a 12 mm washer, sigma_b about 41 MPa > 0.8 x 43.2 = 34.6 MPa: FAIL (crush). With an 18 mm OD washer (A_b 222 mm^2), 12.7 MPa: PASS. Same joint in PETG without a limiter: FAIL (preload retention).

### SS-07 Press fits, snap clips and spring features under sustained deflection
- **Failure prevented:** Press-fit bearings and pins walk out, clips lose grip, living springs take a set, because stress relaxes at constant strain.
- **Check:** For press fits: interference delta, bore d, hub OD D, hub modulus E. Rigid shaft: p = (delta / d) x E / [(D^2 + d^2) / (D^2 - d^2) + nu], hoop stress at bore sigma_h = p x (D^2 + d^2) / (D^2 - d^2), nu = 0.35. For clips and springs held deflected: peak stress from FEA at the held deflection. Long-term retained force = short-term force x relaxation factor.
- **Limit:** sigma_h (or held-deflection peak stress) <= k_c x sigma_d x f_T (same as SS-03). Retained force after 1000 h: assume 50 % of initial for PLA, ABS, ASA, PC and 30 % for PETG, PA12, TPU unless the user supplies relaxation data.
- **Source:** Thick-wall cylinder formula is standard elasticity (not re-sourced here). Allowable from SS-03 (HANDBOOK). The retained-force factors are my judgement from failure investigations; I found no open printed-plastic relaxation data to verify them, **UNVERIFIED**. Guidance only.
- **Severity if violated:** Major (guidance only while UNVERIFIED).
- **Inputs needed:** mating part sizes and material, interference, held deflection, temperature, duration.
- **Measurable from CAD alone?** Partly. Interference and geometry yes if both parts are modelled.
- **Benchmark part:** PETG hub OD 20 mm, bore 10 mm on a steel pin with 0.10 mm diametral interference, E 1500 MPa: p = 7.4 MPa, sigma_h = 12.4 MPa > 0.10 x 40.0 = 4.0 MPa: FAIL (will relax). Interference 0.03 mm: sigma_h = 3.7 MPa: PASS.

### SS-08 Design strength: knock-down from data-sheet values
- **Failure prevented:** Judging a printed part against filament, injection-moulded or best-case printed values it never reaches.
- **Check:** Build design strengths per material and direction: sigma_XY,d and sigma_Z,d = r_Z x sigma_XY,d. Reject any user-entered value that is a filament or moulded value unless it is knocked down.
- **Limit:** If the source is a printed-specimen TDS value (100 % infill, flat or on edge): sigma_XY,d = 0.85 x TDS printed XY value (use the flat, lowest XY value). If only filament or moulded data exist: sigma_XY,d = 0.75 x that value. Never use a TDS Z value directly; use r_Z from the table unless the user supplies their own coupons from the same printer and settings (then the user's mean minus two standard deviations). Defaults: PLA 43.2, PETG 40.0, ABS 28.4, ASA 37.2, PA12 41.9 (from yield), PA12-CF 60.9, PC 58.7, TPU 20.1 MPa (XY); Z = r_Z times these.
- **Source:** Prusament PLA tech sheet: filament tensile yield 57.4 MPa, printed flat 50.8 MPa (ratio 0.885), printed Z 37.6 MPa; all specimens at 100 % infill, 0.2 mm layers; VERIFIED. TDS specimen conditions (100 % infill; Polymaker ASA at 70 °C environment, PC at 90 °C, PA12-CF annealed 80 °C 24 h and dried 48 h; Bambu TPU annealed and dried 12 h), VERIFIED from each sheet. Real-printer Z ratios well below TDS ratios (CNC Kitchen, SS-01), VERIFIED. The 0.85 and 0.75 factors are my choice consistent with the PLA ratio (43.2 / 57.4 = 0.75). Overall **VERIFIED**.
- **Severity if violated:** Major (a check run on raw data-sheet values is not a valid pass).
- **Inputs needed:** material and the type of the strength value supplied.
- **Measurable from CAD alone?** No. Material data rule.
- **Benchmark part:** PLA part with peak XY stress 25 MPa, SF 2. Raw filament value 57.4 / 2 = 28.7 MPa: would PASS (wrong). Design value 43.2 / 2 = 21.6 MPa: FAIL (correct).

### SS-09 Safety factors by load type and consequence
- **Failure prevented:** Thin margins on a material with large print-to-print scatter.
- **Check:** Choose SF from load type and declared consequence. Apply to design strengths of SS-08.
- **Limit:** Short-term or intermittent static load: SF >= 2.0 (failure non-critical), SF >= 4.0 (failure critical: injury, falling load, safety function). Sustained load: use k_c of SS-03 instead. Cyclic load: use SS-10. Impact: SS-11. Direct shear joints (pins, tabs in shear): add x 1.5 to the SF.
- **Source:** Ticona, Designing With Plastic, Table 7.01: intermittent (non-fatigue) loading 25 to 50 % of data-sheet strength (non-critical), 10 to 25 % (critical); section 7.3 also says safety factors should be "increased significantly in direct shear situations", HANDBOOK (VERIFIED wording). Because design strength is already about 0.75 of data-sheet strength, SF 2.0 equals about 38 % and SF 4.0 about 19 % of data-sheet strength, inside Ticona's bands. The x 1.5 shear factor is my value, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Major; Critical where consequence is declared critical.
- **Inputs needed:** consequence of failure (default: non-critical, and the report must say so).
- **Measurable from CAD alone?** No.
- **Benchmark part:** PLA bracket, peak XY stress 15 MPa. Non-critical: allowable 21.6 MPa, PASS. Declared critical: allowable 10.8 MPa, FAIL.

### SS-10 Cyclic load: fatigue limit
- **Failure prevented:** Cracks after thousands to millions of cycles: hinges, vibrating mounts, pedals, levers, fan brackets, snap features opened daily.
- **Check:** For load cases with declared cycles N >= 10^4, take maximum stress in the cycle (tension-dominated) in XY and Z directions, with K_t from SS-05 (no TCD relief for cyclic load). Compare with the fatigue allowable.
- **Limit:** For N >= 10^6: sigma_max <= k_f x sigma_d / SF_f, with k_f from the table (PLA 0.10, ASA 0.25, PC 0.07, PA12 0.17; PETG, ABS, PA12-CF 0.10 by default) and SF_f = 1.0 for PLA (its k_f is already a design value) and 1.5 for the others (their k_f are median fatigue limits). For 10^4 <= N < 10^6: guidance only, report the margin against the 10^6 value. Apply to sigma_Z,d for cyclic interlayer stress. TPU: NOT ASSESSED.
- **Source:** Ezeh and Susmel, Fatigue strength of additively manufactured polylactide (PLA): effect of raster angle and non-zero mean stresses, International Journal of Fatigue 126 (2019) 319-326, https://eprints.whiterose.ac.uk/146276/1/3D-printed%20PLA_plain%20Fatigue_IJFatigue.pdf : recommended design endurance limit at 2 x 10^6 cycles "equal to 10% of the material ultimate tensile strength" (maximum stress basis); median about 16 %; 100 % infill, flat printed, VERIFIED. Mechanical, Fatigue, and Thermal Characterization of ASA, Nylon 12, PC, and PC-ABS Manufactured by FFF, Polymers 18(2) 302, 2026, doi 10.3390/polym18020302, full text opened via https://www.ebi.ac.uk/europepmc/webservices/rest/PMC12845617/fullTextXML : fatigue limits at 10^6 cycles (R = 0.05, staircase) of 25 % of UTS for ASA (8 MPa), 7 % for PC (3.6 MPa), 17 % for Nylon 12 (7.4 MPa), 15 % for PC-ABS, VERIFIED. PETG, ABS and Z-direction fatigue: no open data found, UNVERIFIED defaults. Overall **VERIFIED**.
- **Severity if violated:** Critical for parts whose fatigue failure releases a load; Major otherwise.
- **Inputs needed:** cycle count, load range or max load, mean load, material.
- **Measurable from CAD alone?** No. Needs duty.
- **Benchmark part:** Flat PLA strap 10 x 4 mm, load 0 to F, 10^6 cycles. Allowable 0.10 x 43.2 = 4.3 MPa. F = 150 N (3.75 MPa) PASS; F = 200 N (5.0 MPa) FAIL. Same strap in ASA: 0.25 x 37.2 / 1.5 = 6.2 MPa, 200 N PASS. In PC: 0.07 x 58.7 / 1.5 = 2.7 MPa, 150 N FAIL.

### SS-11 Impact and notch sensitivity
- **Failure prevented:** Brittle fracture when dropped, struck or snapped shut, especially across layers, at notches and in the cold.
- **Check:** If the duty declares impact, drop or shock: (a) find the impact load path and whether it puts layers in tension (SS-01 direction test); (b) check inside radii at the impact load path against SS-05 (r >= 0.5 t); (c) look up notched impact strength of the material in the impact direction; (d) evaluate at the lowest declared service temperature.
- **Limit:** Flag Major if: impact loads layers in tension; or any inside radius on the impact path < 0.5 t; or the material's notched impact strength in that direction is below 5 kJ/m^2 (guidance threshold); or the lowest service temperature is below 0 °C for PLA, PETG or PC. No numeric impact pass is issued: the best verdict is "no impact red flags".
- **Source:** Impact data VERIFIED: Prusament PLA Charpy 12.7 flat vs 5.0 kJ/m^2 in Z (notch type not stated on the sheet); Polymaker ASA Charpy 10.3 XY vs 6.7 Z; Polymaker PETG notched Charpy 2.6 kJ/m^2 XY; Polymaker PC notched Charpy 4.1 kJ/m^2 XY; Polymaker ABS notched Charpy 18.0 kJ/m^2; CNC Kitchen notched Izod PLA 5, PETG 8.6, ASA 18 kJ/m^2; Bambu TPU 125.2 XY vs 88.7 Z kJ/m^2. Ticona section 7.3: "Impact loading should be applied at the lowest expected temperature", HANDBOOK. The 5 kJ/m^2 and 0 °C triggers are my judgement, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Major (Critical if a fracture would expose a person to sharp fragments or drop a load).
- **Inputs needed:** impact duty yes/no, direction, lowest temperature.
- **Measurable from CAD alone?** Partly (radii, orientation); impact energy no.
- **Benchmark part:** PC enclosure corner with declared drop: notched Charpy 4.1 kJ/m^2, FLAG. ASA enclosure printed so the drop face loads in-plane, r = 0.5 t: no flags. PLA latch printed upright so the impact pulls layers apart: FLAG.

### SS-12 UV and outdoor exposure
- **Failure prevented:** Outdoor parts lose strength and embrittle in sunlight.
- **Check:** If duty declares outdoor or direct sun: check material. If not ASA (or a UV-stabilised grade declared by the user with a data sheet), apply the UV knock-down to all design strengths and flag.
- **Limit:** ASA: no knock-down. All other materials in this sheet: Major flag "not UV-rated for outdoor structural use" and k_UV = 0.64 on design strength (the worst measured loss). PLA may use k_UV = 0.95 only for short outdoor service (weeks), declared by the user.
- **Source:** Amza et al. 2021 (SS-06 source): after 24 h dry UV-B exposure, tensile strength fell 5.3 % for PLA and 36 % for PETG, compression strength 6.3 % and 38.3 %; stiffness unchanged, VERIFIED. Polymaker PolyLite ASA TDS: "an alternative to ABS with an improved weather resistance. Its UV resistance and excellent mechanical properties make it the perfect choice for real life applications", VERIFIED. Applying the PETG loss to ABS, PC, PA12 and TPU is my conservative choice, UNVERIFIED. Overall **VERIFIED** for the data and the ASA exemption.
- **Severity if violated:** Major.
- **Inputs needed:** outdoor yes/no, expected outdoor life.
- **Measurable from CAD alone?** No.
- **Benchmark part:** Outdoor PETG bracket, peak XY stress 15 MPa, SF 2: allowable 0.64 x 40.0 / 2 = 12.8 MPa, FAIL plus flag. Same in ASA: 37.2 / 2 = 18.6 MPa, PASS, no flag.

### SS-13 Stiffness and strength derating with temperature
- **Failure prevented:** Deflection and stress checks done at room-temperature stiffness for a part that runs warm.
- **Check:** For declared T between 23 °C and T_L (SS-02): E(T) = E23 for T <= HDT_0.45 - 20 °C; above that, E(T) = E23 - (E23 - 243 MPa) x (T - (HDT_0.45 - 20)) / 20. Use E(T) in the FEA (both XY and Z moduli scaled by the same ratio). Scale all strengths by f_T = E(T) / E23 for SS-03, SS-06, SS-07 and SS-10.
- **Limit:** Deflection and stress checks are re-run at E(T); any existing limit then applies. For PA12 (Tg 34 °C, semi-crystalline) apply the linear form from 23 °C upward (no flat region).
- **Source:** Anchor point E = 35,200 psi (243 MPa) at HDT under 0.45 MPa: Ticona section 4.4, HANDBOOK (VERIFIED wording). HDT values: material table, VERIFIED. The flat-then-linear shape and scaling strength with modulus are my assumptions, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Major (wrong deflection and wrong margins).
- **Inputs needed:** service temperature, material.
- **Measurable from CAD alone?** No.
- **Benchmark part:** PETG, E23 1500 MPa, HDT_0.45 68 °C. At 45 °C: E = 1500 MPa (flat region). At 50 °C: E = 1500 - 1257 x 2 / 20 = 1374 MPa (-8.4 %), so a deflection limit met by 5 % margin at 23 °C fails at 50 °C.

### SS-14 Small layers and minimum layer time (overheating)
- **Failure prevented:** Thin pins, tips, towers and small features printed on top of still-soft layers slump, lose shape, and come out under-sized or blobby where the part is meant to carry load or locate.
- **Check:** From the G-code compute the print time of every layer (or of every island if printed sequentially). Compare with the slicer's own slow-down threshold if present, else the default. Flag layers below the threshold, and flag again if the slicer's minimum print speed prevented it from reaching the threshold. Report which features (by Z range) are affected and whether they are in a stressed region.
- **Limit:** layer time >= slicer threshold. Default thresholds when the slicer value is absent (PrusaSlicer 2.6.0 profile values): PLA 10 s, ABS and ASA 20 s, all others 15 s; minimum print speed 15 mm/s. Bambu Studio defaults are much shorter (PLA 4 s, ABS and ASA 3 s, PC 2 s, generic 8 s); accept them only when the G-code comes from a Bambu printer profile.
- **Source:** PrusaSlicer profile https://raw.githubusercontent.com/prusa3d/PrusaSlicer/version_2.6.0/resources/profiles/PrusaResearch.ini : common slowdown_below_layer_time = 15, min_print_speed = 15; PLA 10; ABSC 20; VERIFIED. Bambu Studio filament profiles, e.g. https://raw.githubusercontent.com/bambulab/BambuStudio/master/resources/profiles/BBL/filament/fdm_filament_pla.json : slow_down_layer_time PLA 4, ABS 3, ASA 3, PC 2, common 8, VERIFIED. Prusa Knowledge Base, Cooling https://help.prusa3d.com/article/cooling_127569 : the slow-down setting extends layer time to the set value, and a high minimum speed can "partially invalidate the minimum layer time", VERIFIED. The link from short layer time to reduced strength of the feature is practitioner experience, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Minor (Major if the affected feature is a load path or a locating pin).
- **Inputs needed:** G-code (the engine has it).
- **Measurable from CAD alone?** No; from G-code yes.
- **Benchmark part:** Single PLA pin 3 mm diameter, 20 mm tall, G-code layer time 2 s, Prusa threshold 10 s: FLAG. Five such pins printed together, layer time 12 s: PASS.

### SS-15 Seam placement on stressed surfaces
- **Failure prevented:** The outer-perimeter start and stop points (seam) stack into a vertical line of small notches that sits on the highest-stressed face, starting a crack.
- **Check:** From the G-code, locate outer-perimeter loop start and end points per layer. If they align (spread < 2 x extrusion width across many layers), map that line onto the FEA result and read the surface stress tangential to the perimeter there.
- **Limit:** Where an aligned seam lies on a surface with tangential tensile stress above 50 % of its allowable, apply a 0.9 knock-down on the local allowable and flag advice to move the seam (rear, hidden corner, or a low-stress face). Random seams: no knock-down.
- **Source:** Prusa Knowledge Base, Layers and perimeters (link in SS-04): the seam scar in single-perimeter walls "is also a weak point of the print", VERIFIED (qualitative). Sevim, Investigation of the Effect of Z-Seam Locations on Mechanical Properties in 3D Printing, Erciyes University Journal of Institute of Science and Technology 41(2), 2025, https://dergipark.org.tr/tr/download/article-file/5081100 : seam placement changed compressive strength of PLA re-entrant cells by about 6 % in the reported values (abstract claims about 10 %), VERIFIED. The 0.9 factor and 50 % trigger are my choice, UNVERIFIED. Overall **HANDBOOK**.
- **Severity if violated:** Minor (Major for thin-walled hoop-loaded rings and tubes).
- **Inputs needed:** G-code.
- **Measurable from CAD alone?** No; from G-code plus FEA yes.
- **Benchmark part:** PLA ring 30 mm OD, 3 mm wall, internal pressure-like hoop load, aligned seam at the peak hoop stress line: FLAG and 0.9 knock-down. Same ring with random seams, or seam placed 90° from the peak: PASS.

### SS-16 Moisture and immersion
- **Failure prevented:** Nylon parts lose stiffness and toughness when they take up water; parts sized dry become loose or too floppy in humid or wet service.
- **Check:** If duty declares humid (above 70 % RH long term), outdoor, or immersion: apply moisture factors by material.
- **Limit:** PA12 and PA12-CF: E x 0.92 and notched impact x 0.74 (strengths unchanged). TPU (equilibrium absorption 1.16 %): NOT ASSESSED for property change, flag. PLA, PETG, ABS, ASA, PC (equilibrium or 4-week absorption 0.25 to 0.40 %): no factor. PA6 and PA66: NOT ASSESSED (out of scope).
- **Source:** Polymaker PolyMide PA12-CF TDS V5.1: annealed and dried 48 h: E 3304 MPa, XY 71.6, Z 43.3 MPa, Charpy 12.5 kJ/m^2; annealed then immersed in water 3 days: E 3054 MPa, XY 73.4, Z 42.0 MPa, Charpy 9.2 kJ/m^2; equilibrium absorption about 1.5 %, VERIFIED. Absorption values: Prusament PLA 0.3 %, Prusament PETG 0.3 % (4 weeks), Polymaker ASA 0.40 %, ABS 0.35 %, PC 0.253 %, Bambu TPU 1.16 %, VERIFIED. Using the PA12-CF factors for neat PA12 is my assumption, UNVERIFIED. Overall **VERIFIED**.
- **Severity if violated:** Major for PA12 stiffness-limited or impact parts; Minor otherwise.
- **Inputs needed:** humidity or immersion duty.
- **Measurable from CAD alone?** No.
- **Benchmark part:** PA12-CF latch with a user impact requirement of 10 kJ/m^2: dry 12.5 PASS; immersed duty 12.5 x 0.74 = 9.2, FAIL.

### SS-17 Chemical exposure and environmental stress cracking
- **Failure prevented:** Crazing and cracking of stressed parts in contact with solvents, fuels, oils, cleaners or disinfectants (classic on PC and ABS).
- **Check:** If the duty declares chemicals, look the pair (material, chemical) up in a resistance table supplied by the material maker or the user. If the part is stressed (any tensile stress above 10 % of sigma_d) and the pair is not rated resistant, flag.
- **Limit:** Pair rated "resistant" by a supplied table: pass. Not rated or "limited": Major flag, NOT ASSESSED for strength. No table available: NOT ASSESSED.
- **Source:** I opened no printed-part chemical resistance data with numbers. UltiMaker TPU 95A TDS states "good corrosion resistance to many common industrial oils and chemicals" (qualitative only). The 10 % stress trigger is my judgement. **UNVERIFIED**, guidance only.
- **Severity if violated:** Major (guidance only while UNVERIFIED).
- **Inputs needed:** declared chemicals, contact type (splash, immersion, vapour), temperature.
- **Measurable from CAD alone?** No.
- **Benchmark part:** PC clip under 15 % of sigma_d tensile stress, declared contact with an unrated solvent: FLAG / NOT ASSESSED. Same clip with no chemical declared: rule not triggered.

---

## Not testable by this engine
- Actual layer bonding quality of the user's print: nozzle temperature, fan, chamber temperature, wet filament, under-extrusion and voids change Z strength by a factor of two or more. Only coupons from the user's printer can close this.
- Residual stress, warping and layer cracking on large ABS, ASA, PC and nylon parts.
- Creep and relaxation over months, under varying temperature, or under combined load and humidity; creep of TPU.
- Fatigue with self-heating at high frequency, variable amplitude spectra, and fatigue across layers (no open data found).
- Long-term outdoor ageing beyond accelerated UV: hydrolysis of PLA, thermal cycling, ozone.
- Environmental stress cracking with real chemicals, cleaning agents and disinfectants.
- Impact energy and drop survival as numbers; dynamic fracture.
- Large-strain behaviour of TPU and any elastomer (linear FEA is not valid).
- Effects of colour, additives, filler fraction and batch-to-batch variation (CNC Kitchen has shown colour changes PLA strength).
- Annealing: strength, heat resistance and dimensional change after annealing (for example HT-PLA grades) unless the user supplies post-anneal data.
- PA6 and PA66 moisture-dependent properties.
- Flammability, food contact, biocompatibility, electrical properties.

## Top five
1. **SS-01 Interlayer tension and shear** with realistic r_Z defaults: the most common real failure, and the engine already computes sigma_zz.
2. **SS-04 Perimeter and infill aware model**: removes the biggest single false PASS (solid assumption on a 2-wall, 20 % infill part).
3. **SS-02 Service temperature ceiling**: cheap, catches every PLA-in-a-car failure.
4. **SS-03 Sustained load creep allowable**: a static pass is not a pass for anything that hangs, clamps or holds.
5. **SS-05 Stress concentration at corners and layer steps**: turns singular FEA peaks into a defensible, radius-based verdict.
