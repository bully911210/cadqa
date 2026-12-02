# Independent technical review of the cadqa rule sheets

Reviewer stance: independent chartered mechanical engineer. I did not see how these sheets were written. My job is to challenge them before any rule becomes software that tells a maker a printed part is safe.

Sheets reviewed: `service_and_strength.md` (SS), `features_and_assembly.md` (MF), `rotating_pressure_validation.md` (R), against `TEMPLATE.md`.

Method: I read every rule. I recalculated every worked example (Python, double precision). I opened 33 of the cited sources and searched them for the number claimed (PDFs converted to text and searched, web pages fetched). Section 4 lists each mismatch and its URL.

Verdict key: **A** = APPROVE, **AWC** = APPROVE WITH CHANGES, **G** = DEMOTE TO GUIDANCE (cannot fail a part), **R** = REJECT. **Blocking** means the rule must not ship until the change is made, because as written it can pass a part that fails in service.

---

## 1. Summary of verdicts

### 1.1 Service and strength (SS)

| Rule | Name | Verdict | One-line reason |
|---|---|---|---|
| SS-01 | Interlayer tension and shear | AWC | Sound. Severity should follow the declared consequence. Interlayer shear limit is an extension of a moulding rule. |
| SS-02 | Service temperature ceiling | AWC | PLA ceiling conflicts with the R sheet's opened HDT (49 °C). PA12 ceiling sits 21 °C above its Tg. |
| SS-03 | Sustained load, creep | AWC | Good rule, but it must also govern rotors, pressure parts and press fits, which the other sheets leave without any creep check. |
| SS-04 | Perimeter and infill model | AWC | Core model is self-contradictory. Skins at ±45° raster are ignored. Labelled VERIFIED, but it is not. |
| SS-05 | Stress concentration | AWC | K_t rule sound. The TCD relief must be removed or tightly fenced. |
| SS-06 | Bolted joints, bearing stress | AWC | Merge MF-16 into it. K factor conflict. Benchmark area arithmetic is inconsistent. |
| SS-07 | Press fits and held deflection | AWC | Hoop-stress limit should be able to fail parts. It must replace MF-15's limit. Use upper-bound E. |
| SS-08 | Design strength knock-down | AWC | Correct idea and arithmetic. Labelled VERIFIED, but the knock-down factors are the author's own. |
| SS-09 | Safety factors | AWC | Defaulting an undeclared consequence to "non-critical" lets load-holding parts pass by omission. |
| SS-10 | Fatigue | AWC | Default k_f for unknown materials is not conservative. UNVERIFIED k_f values are used to fail parts. There is a gap from 10^3 to 10^4 cycles. |
| SS-11 | Impact and notch sensitivity | G | Flags only, and every trigger is UNVERIFIED. It is guidance already in practice, so label it that way. |
| SS-12 | UV and outdoor | AWC | 0.64 comes from a 24 h test and is not a floor for multi-year outdoor service. |
| SS-13 | Temperature derating | AWC | Derating is not applied to the short-term static checks (SS-01, SS-09). The PA12 curve is undefined. |
| SS-14 | Minimum layer time | G | The threshold is verified as a slicer setting, but its link to part failure is not. |
| SS-15 | Seam placement | G | Its 0.9 factor and 50 % trigger are both UNVERIFIED, so under the template it cannot change a verdict. |
| SS-16 | Moisture and immersion | AWC | Factors come from 3-day immersion, which is not equilibrium. The Z modulus drop (0.84) is missed. |
| SS-17 | Chemical exposure, ESC | G | Already UNVERIFIED. Keep it as guidance and make the flag prominent for PC and ABS. |

### 1.2 Features and assembly (MF)

| Rule | Name | Verdict | One-line reason |
|---|---|---|---|
| MF-01 | Fit clearance by fit type | AWC | Bands are reasonable. The press-fit evidence cited is a plastic-ringed bearing on an industrial printer. |
| MF-02 | Clearance holes, counterbores | A | ISO 273 and ISO 4762 values check out. |
| MF-03 | Heat-set insert boss | AWC | The hole tolerance band is UNVERIFIED but fails parts. The boss wall is Major, not Critical. |
| MF-04 | Elephant foot | A | |
| MF-05 | Horizontal holes, min hole | A | Hubs 5 mm bridge and 45° overhang confirmed. |
| MF-06 | Nut traps | A | ISO 4032 values check out. |
| MF-07 | Bearing and magnet pockets | AWC | Press band must be checked by SS-07 (creep) and not only by MF-15. |
| MF-08 | Self-tapping bosses | AWC | The EJOT flyer is generic. Split risk depends on boss axis relative to layers, which is not checked. |
| MF-09 | Mesh faceting | A | Geometry and benchmark correct. |
| MF-10 | Tool access, assembly order | AWC | "Assembly impossible" is not Critical. Envelope margins are judgement. |
| MF-11 | Minimum printable features | A | |
| MF-12 | Cantilever snap fits | AWC | Use the shared material table. A clip that stays deflected must also pass SS-07. |
| MF-13 | Fastener edge distance | A | Hubs "wall = d" confirmed. |
| MF-14 | Printed threads and gears | A | |
| MF-15 | Press-fit hoop stress | AWC, **blocking** | As written it passes 29 MPa of sustained hoop stress in PLA at SF 1.0 on a raw data-sheet yield. It also gets the layer direction wrong. Dangerous. |
| MF-16 | Bearing stress under heads | R | Duplicates SS-06 with a different K and a different allowable. Fold its washer and limiter checks into SS-06. |
| MF-17 | Tolerance stack-up | AWC | Say whether T_i is ± or full band. Add thermal growth for mixed-material chains. |
| MF-18 | Living hinges | AWC | "FAIL for PLA" is not in the cited source. Make it a WARN. |

### 1.3 Rotating, pressure and validation (R)

| Rule | Name | Verdict | One-line reason |
|---|---|---|---|
| R01 | Running clearance | AWC | Use SS-02's T_L, not HDT minus 10. Add creep growth for continuously running rotors. |
| R02 | Unbalance vs balance grade | AWC | The 25 % CAD share is judgement, so make it a HOLD and not a FAIL. A CAD pass says nothing about the printed rotor. |
| R03 | Air-tightness of walls | AWC | Wall thresholds are judgement: flag only. Carry over the study's own 2.5 Pa/s criterion. |
| R04 | Calibration coupon | AWC | Make it mandatory for R rules only. Elsewhere it should upgrade MF-01 to `calibrated`. |
| R05 | Measured-part feedback | A | |
| R06 | Shaft clamp stack | AWC | Benchmark uses a 6 mm mean friction radius for an M6 nut (about 4.1 mm is realistic). |
| R07 | Bolted cover and plate | AWC, **blocking** | Uses the clamped-edge stress for a bolted lid. The simply supported stress is 1.68 times higher, and the pass benchmark fails under it. Dangerous. |
| R08 | Hoop stress, pressure allowable | AWC, **blocking** | "Sustained pressure > 1 h: guidance only" means an ordinary housing that holds pressure can never fail. Dangerous. |
| R09 | O-ring groove | A | Parker values confirmed. Benchmark correct. |
| R10 | Burst speed and margin | AWC | No creep or start-stop fatigue check for a rotor that runs for hours. The coupon statistic is weak. |
| R11 | Bearing L10 | AWC | Add a static (C0) check and a check on how hot the printed seat runs. a1 values confirmed. |
| R12 | Critical speeds | AWC | Ignoring printed housing stiffness can overstate n_c by a factor of 3. The API 610 figure is quoted out of context. |
| R13 | Tensile coupons | AWC | Mean minus 2s from five bars is not a lower bound. Use a tolerance factor. |
| R14 | FEA credibility | A | It gates a PASS without ever failing a part. This is the right asymmetry. |
| R15 | Overspeed proof test | AWC | Proof spinning a plastic part can damage it. Add a sacrificial burst test and post-test acceptance. |
| R16 | Hydrostatic proof, leak test | AWC | Benchmark energy is at working pressure, not test pressure. Refuse pneumatic proof outright. |
| R17 | Containment and guarding | AWC | The 10 J threshold reads as "no guard needed below 10 J". Small fragments still blind people. |
| R18 | Relief device | A | |

### 1.4 Counts

| Sheet | APPROVE | APPROVE WITH CHANGES | DEMOTE TO GUIDANCE | REJECT |
|---|---|---|---|---|
| SS (17) | 0 | 13 | 4 | 0 |
| MF (18) | 8 | 9 (1 blocking) | 0 | 1 |
| R (18) | 4 | 14 (2 blocking) | 0 | 0 |
| **Total (53)** | **12** | **36 (3 blocking)** | **4** | **1** |

---

## 2. Framework issues (apply to every sheet)

These matter more than any single rule.

**F1. The template's confidence rule points the wrong way for safety.** TEMPLATE.md says an UNVERIFIED limit "can never fail a part". Several of the most important safety limits are author judgement:
- R10 burst margins 1.5 and 2.0
- R08 design factor 0.25
- R17 energy thresholds
- R01 gap floor
- R06 positive-drive requirement
- SS-02 temperature margins
- SS-04 zero-strength core

Read strictly, the rotor and pressure rules could never fail a part. The tool would then default to passing exactly the parts most likely to hurt someone. Change the template so that:
- no PASS may rest on an UNVERIFIED or judgement limit;
- a judgement limit in a Critical-severity rule may produce **HOLD: not shown safe** (it blocks a PASS and is shown as engineering judgement), but never a PASS;
- a judgement limit in a Major or Minor rule stays guidance.

R14 already works like this and is the model to follow.

**F2. Silent defaults turn omissions into passes.** These defaults all assume the benign case:
- SS-09: undeclared consequence means non-critical;
- SS-02 and SS-13: undeclared temperature means 23 °C;
- SS-03: undeclared duration means short-term.

A shelf hook holding a pot plant over a cot passes all three by omission. For any part that the load case shows is load-bearing, the engine must ask for consequence, duration and temperature before it issues a PASS. Without them the verdict is "conditional: assumed non-critical, short-term, 23 °C", printed as the headline and not as a footnote.

**F3. One material table.** There are three sets of material numbers:
- the SS table;
- the R sheet header (SD3D PLA);
- inline values in MF-12 and MF-15.

They disagree (PLA HDT 55 vs 49 °C, E 2200 vs 2300 MPa, raw yield 50 MPa vs design 43.2 MPa). Build one table, owned by SS-08, and make every sheet read from it.

**F4. Strain-controlled checks need upper-bound stiffness.** SS-07, MF-12 and MF-15 impose a displacement and compute stress from it. Here a low E is *non*-conservative. CNC Kitchen measured printed PLA at 3300 MPa, while the SS table uses 2200 MPa. Use the lower E for deflection and buckling, and the upper E (default 1.5 times the table value, or a coupon value) for strain-controlled stress.

**F5. Ticona Table 7.01 is a preliminary-design table.** Its own footnote says the ranges "are intended for preliminary design analysis only, and are not to be used in place of thorough product testing" (verified). The SS sheet uses it for k_c and SF, which is reasonable. But the report wording must say "meets preliminary design allowables". It must never say "safe".

**F6. Severity calibration.** Critical should mean that people can be injured or that a load or pressure is released. Rules that are Critical regardless of consequence:
- SS-01 always;
- MF-03 boss wall;
- MF-10 insertion path;
- MF-15 always.

Make severity follow the declared consequence: Critical when the part holds a load, pressure or speed whose release could injure; Major otherwise. A split insert boss on a desk-tidy is Major.

---

## 3. Rule detail (everything that is not a plain APPROVE)

### Service and strength

**SS-01 Interlayer tension and shear: AWC**
- Arithmetic checked: 0.85 x 50.8 = 43.2, x 0.55 = 23.8, /2 = 11.9 MPa. 10 MPa passes and 15 MPa fails. Correct.
- The CNC Kitchen ratios (55 / 46 / 29 %) come from hook tests (bending of a structural part), not tensile coupons. Label them HANDBOOK as material Z/XY ratios, not VERIFIED.
- Interlayer shear = 0.5 x Z tensile is Ticona's general rule (verified) applied to the bond plane. That is judgement. Keep it as a fail-capable limit only under F1's HOLD logic.
- Severity: Critical only when the consequence is declared critical or the part holds a load (F6).
- Add: r_Z defaults assume dry filament and default cooling. If the G-code shows part-cooling fan at 100 % on ABS, ASA or PC, apply the "open" value whatever chamber the user declares.

**SS-02 Service temperature ceiling: AWC**
- The R sheet opened the SD3D PLA data sheet: HDT 49 °C (verified, load not stated). SS-02's own wording ("use the lowest HDT published by any opened source") then gives PLA T_L = 49 - 15 = 34 °C, not 40 °C. Set generic PLA T_L = 35 °C. Allow 40 °C only when the user declares Prusament or a filament with a 0.45 MPa HDT of at least 55 °C.
- PA12: T_L = 55 °C is 21 °C above Tg (34 °C). Above Tg a semi-crystalline polymer creeps fast. Require SS-03 with the critical k_c above Tg, or cap the sustained-load ceiling at Tg + 10 °C until creep data exist.
- R01's "HDT minus 10 °C" must be replaced by this rule's T_L (see conflicts).

**SS-03 Sustained load: AWC**
- Arithmetic checked (6.5 MPa allowable; 5.0 passes, 10 fails; PETG 4.0).
- Source checked: Waseem et al. report a 2.103 h mean rupture at 15 MPa for the *optimised* setting (0.1 mm layers, 100 % infill). This supports the low k_c.
- Change 1: state that this rule governs every load held longer than 1 h, including centrifugal load on a rotor that runs (R10), held pressure (R08), press-fit hoop stress (MF-15, SS-07) and held snap deflection (MF-12). At present the R sheet and MF-15 have no creep check at all.
- Change 2: for PLA and PETG above 30 °C, the f_T from SS-13 is too gentle, because creep near Tg grows far faster than modulus falls. Until data exist, use the critical k_c for any sustained load above Tg - 25 °C.

**SS-04 Perimeter and infill model: AWC**
- Arithmetic checked: I_solid 1666.7, shell 767.7, core 179.8, effective 947.5 mm^4, giving 15.0 / 26.4 / 18.5 MPa and a 1.76 times deflection ratio. All correct.
- Internal contradiction: the rule says the core "carries no stress for strength purposes" below 40 % infill, yet keeps E_core in the stiffness model. The stiffness model makes the core carry load and lowers the shell stress. Ignoring the core gives 32.6 MPa, not 26.4 MPa. Pick one approach. My recommendation: for strength, compute shell stress with the core stiffness included (realistic), and *also* check the core's own stress against rho_i x sigma_d at every density (do not just set it to zero).
- Missing failure mode: in a flat-printed bending part the extreme fibres are the top and bottom skins, printed at ±45° raster, not the perimeters. Raster-angle strength is lower than perimeter strength. Use 0.8 x sigma_XY,d in skins unless the slicer shows the skins aligned with the stress (judgement, HOLD only).
- Label: the headline is VERIFIED, but the zero-core choice and the two-zone model are the author's own. In the MDPI source the moduli (595 and 1051 MPa) appear in the Discussion and are not labelled as control values. Also, those specimens are whole printed specimens, so they do not verify a core-only scaling. Headline should be HANDBOOK.

**SS-05 Stress concentration: AWC**
- K_t values and the 0.5 mm minimum radius were confirmed word for word in Ticona section 8.10.
- The TCD point-method relief (2.05 mm) comes from one study: one ABS, UTS 23 MPa, K_IC 2.6 MPa√m (Ng and Susmel, verified). The same study could not use the line method because 2L exceeded half the net width. On a typical 3 to 6 mm printed wall, reading stress 2.05 mm from the notch root largely removes the notch. **Remove the TCD option**, or allow it only for user-declared ABS with a net section of at least 4L (16 mm) and flat printing.
- The 4 x layer height staircase rule is judgement. It is fine as a conservative trigger.

**SS-06 Bolted joints: AWC**
- Arithmetic: F = 2817 N is correct. The benchmark uses inner diameter 7.5 mm for the 12 mm washer (68.9 mm^2) but 6.4 mm for the 18 mm washer (222 mm^2). With 7.5 mm it is 210 mm^2 and 13.4 MPa. Use one inner diameter.
- Source caveat: Amza et al. measured *untightening torque* (3.3 % / 11.5 % drop) and equate it with clamp force. Breakaway torque is a poor proxy for residual preload. Keep it as HANDBOOK evidence only.
- The benchmark FAILs the very joint (PLA, 41 to 45 MPa bearing) that the source shows surviving with 3.3 % loss. That is acceptable as conservatism, but the report should then say "exceeds a conservative crush allowable", not "will crush".
- Merge MF-16 here: keep MF-16's washer-presence WARN, ISO 7089 washer table and SPIROL limiter-length check. For K, see the conflicts table.

**SS-07 Press fits and held deflection: AWC**
- Arithmetic checked: p = 7.44 MPa, sigma_h = 12.4 MPa, and 3.7 MPa at 0.03 mm. Correct.
- The hoop-stress limit uses SS-03's HANDBOOK k_c, so it is not UNVERIFIED. The sheet has made the whole rule guidance only because the retained-force factors are unverified. Split it: **the hoop-stress check may fail parts** (Critical when it is a bearing seat carrying load). The retained-force factors stay guidance.
- Use upper-bound E (F4).
- This limit supersedes MF-15's.

**SS-08 Design strength: AWC**
- All eight defaults were recomputed and are correct (43.2, 40.0, 28.4, 37.2, 41.9, 60.9, 58.7, 20.1 MPa).
- Label: the 0.85 and 0.75 factors are calibrated on one filament (Prusament PLA). Headline should be HANDBOOK, not VERIFIED.
- The Polymaker ASA and PC XY values were printed in 70 °C and 90 °C environments (verified for ASA). The XY knock-down for those two should be 0.75, not 0.85, unless the user declares a heated chamber.
- User coupons: align with R13 (see the defaults table).

**SS-09 Safety factors: AWC**
- Values confirmed in Ticona Table 7.01: intermittent 25 to 50 % non-critical and 10 to 25 % critical; "increased significantly in direct shear".
- Change the default consequence handling as in F2.
- Rotating and pressure parts are critical by definition. SS-09's SF 4.0 applies to them (see conflicts).

**SS-10 Fatigue: AWC**
- Arithmetic checked (4.3, 6.2, 2.7 MPa, with verdicts as stated).
- Ezeh and Susmel verified: sigma_max = 0.1 x UTS at 2 x 10^6 cycles, PS > 90 %, flat printed, 100 % infill. PS 90 % means 1 in 10 fails at that stress. SF_f = 1.0 is acceptable for non-critical duty only. For critical duty use SF_f = 1.5 on PLA as well.
- The 2026 Polymers paper was verified: ASA 25 %, PC 7 %, PA12 17 %, PC-ABS 15 % at R = 0.05, staircase, 10^6 run-out. Because PC is 0.07, the 0.10 default for "PETG, ABS, PA12-CF" is not conservative. **Default for any material without data: 0.07**, and mark it HOLD-only (F1), because those values are UNVERIFIED but currently fail parts.
- Z-direction fatigue (k_f x sigma_Z,d) has no data at all, so HOLD only.
- Gap: 10^3 to 10^4 cycles is unchecked. A clip opened twice a day reaches 10^4 cycles only after 14 years. Add a low-cycle screen: for 10^3 <= N < 10^4, sigma_max <= 0.3 x sigma_d / SF (judgement, HOLD).

**SS-11 Impact: G**
Every trigger is UNVERIFIED and the rule never fails a part. Label it guidance formally. Two cautions for the report text:
- The notched Charpy (Polymaker) and notched Izod (CNC Kitchen) figures quoted side by side are not comparable (PETG 2.6 Charpy vs 8.6 Izod).
- "No impact red flags" must not be presented as an impact pass.

**SS-12 UV and outdoor: AWC**
- Amza verified: tensile -5.3 % (PLA) and -36 % (PETG) after a *24 h* dry UV-B exposure. That is a short accelerated test, not a lifetime figure. Change: for non-UV-stabilised materials with declared outdoor service over 6 months, structural verdict = NOT ASSESSED (HOLD). Use k_UV = 0.64 only for service under 6 months.
- ASA "no knock-down" rests on marketing text ("improved weather resistance"). Keep the ASA exemption but apply 0.9 for service over 2 years (judgement, HOLD).

**SS-13 Temperature derating: AWC**
- Arithmetic checked (PETG 1374 MPa at 50 °C).
- Ticona's 35,200 psi (243 MPa) anchor confirmed.
- f_T is applied only to SS-03, SS-06, SS-07 and SS-10. It must apply to **every** strength check, including SS-01 and SS-09. Short-term strength falls with temperature too.
- "PA12: apply the linear form from 23 °C upward" is not a formula. Write it: E(T) = E23 - (E23 - 243) x (T - 23) / (HDT_0.45 - 23).

**SS-14 Minimum layer time: G**
Slicer values were verified exactly: PrusaSlicer 2.6.0 common 15 s, PLA 10 s, ABSC 20 s, min speed 15 mm/s; Bambu PLA 4 s. The link to reduced strength is practitioner experience. Keep it as a flag.

**SS-15 Seam placement: G**
The 0.9 factor and 50 % trigger are UNVERIFIED (the cited study shows about 6 % in its numbers). Under the template it cannot alter an allowable. Keep it as advice.

**SS-16 Moisture: AWC**
- Polymaker PA12-CF TDS checked: XY E 3304 to 3054 (0.92); **Z E 1801 to 1520 (0.84)**; Z strength 43.3 to 42.0 (not "unchanged"); Charpy 12.5 to 9.2 (0.74). Use 0.84 on the Z modulus.
- The wet values are after 3 days of immersion. The TDS gives about 1.5 % at equilibrium, so 3 days is likely short of equilibrium and the long-term loss will be larger. Mark the factors as lower-bound losses.
- Neat PA12 using the CF factors is UNVERIFIED: HOLD only.

**SS-17 Chemical, ESC: G**
Correctly unverified. In the report, show a declared chemical on stressed PC or ABS as a prominent Major flag, because ESC in those two is common.

### Features and assembly

**MF-01 Fit clearance: AWC**
- Prusa "at least 0.3 mm" for movable parts and "accurate to at least 0.2 mm" verified.
- **Source mismatch:** the University of York case was a 26 mm *plastic-and-glass igus* bearing in ASA, printed on a Stratasys F170 at 0.254 mm layers. A plastic outer ring absorbs interference that a steel ring would not. It does not support a press band for steel ball bearings on hobby printers. Keep the band (Sovol supports 0.05 to 0.10 per side), but drop York as support for steel bearings.
- Tie to R04: when a coupon exists, use measured offsets and treat the printer as `calibrated`.
- Add: steel shaft in a printed bore with T_max declared. Clearance changes by (alpha_plastic - alpha_steel) x d x dT. For PLA (41 x 10^-6) over a 30 K rise on a 22 mm bore, that is about +0.02 mm diametral. It is small, but the change has the opposite sign at cold.

**MF-03 Heat-set insert boss: AWC**
- The CNC Kitchen table was confirmed row by row on the 3DJake page. The M8 row there lists D3 9.7 mm (not identical to M6, as the sheet says), and an 8.7 mm insert OD with a 9.7 mm hole is impossible, so leaving M8 out is correct.
- The hole band (+0.2 / -0.3) is UNVERIFIED but FAILs parts. Make it a WARN (or HOLD). Wall and depth stay fail-capable.
- Severity: wall violations are Major (Critical only for a structural or overhead joint, F6).
- Auto-match: the "M3 Voron" insert (hole 4.4 mm) and "M3 short" (L 3.0 mm) sit in the same band. Auto-match must not apply the 5.7 mm depth rule to a 4.4 mm hole without confirmation.

**MF-07 Bearing and magnet pockets: AWC**
- Bearing d/D/B values agree with standard series.
- The press band D - 0.20 to D - 0.05 in PLA with a steel ring gives up to about 0.9 % hoop strain. Applying SS-07 at 23 °C, the PLA allowable is 6.5 MPa, which a 0.10 mm interference on a 22 mm bore already uses up (9 MPa at E 2200). So most printed press-fit bearing seats will fail SS-07 as a sustained fit. That is honest: printed press fits relax. The report should recommend a slip fit plus retention (adhesive, clamp ring, circlip) for any bearing that carries load.

**MF-08 Self-tapping bosses: AWC**
- EJOT flyer confirmed: d_h = 0.7 to 0.8 x d1 "(material depending)", d_T = 2 x d1, d_C = 1.05 x d1. The flyer is generic. The engine should accept the maker's material-specific table when supplied.
- Add an orientation check. A boss whose axis is horizontal puts the screw's hoop stress across layers over part of its circumference and splits far more easily than a vertical boss. WARN on horizontal-axis bosses (judgement).

**MF-10 Tool access: AWC**
- ISO 2936 key lengths and ISO 2725-1 socket diameters match the cited tables.
- Severity: an impossible insertion path is Major (redesign), not Critical (F6).
- Add alternatives before failing: ball-end keys (about 25° tilt), stubby keys and 1/4 in bit drivers, so the engine does not FAIL a joint a maker can reach. The 1 mm margin and 60° swing remain judgement (WARN).

**MF-12 Snap fits: AWC**
- Bayer factors confirmed word for word: semi-crystalline "almost to the yield point", amorphous "about 70 % of the yield strain", glass-filled "about half the elongation at break", "about 60 %" for frequent separation, and the 1.09 tapered coefficient. Fictiv's 50 % Z reduction confirmed.
- Benchmark arithmetic correct (0.56 % and 3.5 %).
- Change: take yield strain per material from the shared table (F3), not only Prusament PLA. A clip that stays deflected after assembly must also pass SS-07 (sustained). Root fillet below 0.5 h should raise the strain by a K_t from SS-05, not only WARN.

**MF-15 Press-fit hoop stress: AWC, blocking (dangerous as written)**
- Arithmetic checked: 9.05, 9.70, 29.1 and 58.2 MPa.
- The formula is fine. The limit is not:
  1. It uses the raw Prusament yield (50 MPa) at SF 1.0. That breaks SS-08 (never use raw data-sheet values) and SS-09 (minimum SF 2).
  2. A press fit is a permanent load. The SS sheet's own evidence (Waseem) shows optimised printed PLA rupturing in about 2 h at 15 MPa. MF-15 PASSES 29 MPa.
  3. "Hoop stress acts across layer lines in a vertical-axis pocket" is wrong. In a vertical (Z) pocket the hoop direction lies in the layer plane, along the perimeters. The weak points there are the seam and the bond between adjacent perimeters. Hoop stress crosses layers in a *horizontal*-axis pocket, which then needs the Z design strength.
  4. With strain imposed, stress tends to (delta/d) x E as the wall thins. Using the lower-bound E understates it: at E 3300 MPa (CNC Kitchen) the 0.30 mm case is 45 MPa, not 29 MPa.
- Fix: replace the limit with SS-07 (k_c x sigma_d x f_T, Z strength for horizontal-axis pockets, upper-bound E). Keep Critical only where the seat carries load.

**MF-16 Bearing stress under heads: R (merge)**
It duplicates SS-06 with K = 0.2 against SS-06's 0.3, and with 0.5 x compressive yield against SS-06's 0.8 x tensile design strength. Two rules on the same joint giving different verdicts is worse than one. Move the washer-presence check, the ISO 7089 table and the SPIROL limiter-length check into SS-06. Benchmark arithmetic was correct (55 and 26 MPa).

**MF-17 Tolerance stack-up: AWC**
- Scholz formulas confirmed (Boeing review). Benchmark arithmetic correct.
- State that T_i is a ± value (the benchmark treats it as ±).
- Add thermal growth for chains that mix steel and plastic, using the declared temperature range.
- When an R04 coupon exists, replace the default T_i with measured scatter.

**MF-18 Living hinges: AWC**
- Hubs confirmed: FDM 0.4 to 0.6 mm, at least two layers, nylon 12 or a flexible second material, build the hinge width layer by layer.
- **Source mismatch:** Hubs does not say PLA is unsuitable (a PLA hinge appears in a photo caption). "FAIL for PLA" is therefore UNVERIFIED: make it a WARN. The orientation FAIL is supported.

### Rotating, pressure and validation

**R01 Running clearance: AWC**
- Arithmetic checked: growth 0.048 mm, thermal 0.062 mm, running gap 0.219 mm (FAIL) and 0.719 mm (PASS). Formula agrees with the solid-disc solution.
- Use SS-02's T_L in place of "HDT minus 10 °C" (one rule, one number).
- Add creep growth. A PLA rotor running for hours at stress sigma grows more than its elastic u(R). Until creep data exist, multiply the centrifugal growth by 2 for running durations over 1 h (judgement, HOLD).
- The gap floor (0.3 mm) is judgement: HOLD, not FAIL (F1). The benchmark already says "advisory", which contradicts the Limit line. Make them agree.

**R02 Unbalance: AWC**
- ISO 1940-1 confirmed: equation 6, U_per = 1000 (e_per Ω) m / Ω; G 6.3 lists fans, pumps and turbo-chargers; G 2.5 lists compressors and gas and steam turbines; 0.7 / 0.3 inboard allocation. Benchmark arithmetic correct (0.60 g.mm, 0.66 N, 5.0 g.mm, 5.5 N).
- The 25 % CAD share is UNVERIFIED: HOLD. A FAIL at 100 % of U_per is verified.
- The report must say that a symmetric CAD rotor passing is not a balanced printed rotor (seams and infill dominate). Require a trial-weight or balancing run before R15.

**R03 Air-tightness: AWC**
- Szczech and Sikora checked:
  - PLA at about 2 bar;
  - 0.8 mm walls at 0.10 and 0.15 mm layers leaked about 1.3 Pa/s (never above 1.8 Pa/s);
  - 0.2 mm layers leaked about 31 times as much;
  - repeat scatter up to ±90 %;
  - the authors propose **2.5 Pa/s** as their acceptance criterion, which the sheet should carry into R16;
  - the paper does not state the perimeter count (the "two lines" in the sheet is inference).
- The 3-perimeter / 1.2 mm rule is judgement. Flag only. The R16 test decides.

**R04 Calibration coupon: AWC**
Make it mandatory only for R rules. For MF rules a logged coupon sets `calibrated` and replaces default offsets. It must not make every MF fit NOT ASSESSED, because that would make the tool useless for enclosures.

**R06 Clamp stack: AWC**
The benchmark uses r_mean = 6 mm for an M6 nut face. About 4.1 mm is realistic ((10/2 + 6.4/2)/2), giving 0.62 N.m. The conclusion stands. Under F1, positive drive becomes HOLD (judgement, which I endorse). Use K = 0.3 for friction capacity (see defaults).

**R07 Bolted cover: AWC, blocking (dangerous as written)**
- Arithmetic checked: clamped stress 20.4 MPa at h = 3 mm and 2.87 MPa at h = 8 mm; deflection 0.054 mm clamped and 0.21 mm with the ratio (5 + nu)/(1 + nu). The ratio was confirmed in Wierzbicki (LibreTexts). That page gives no simply supported stress formula.
- The sheet decides to "evaluate stress with the clamped formula" because it could not find the simply supported stress. That is non-conservative for a bolted lid, which behaves close to simply supported. The simply supported centre stress is sigma = 3 (3 + nu) p R^2 / (8 h^2). I verified it in CodeCogs, "Stresses and Strains in loaded Circular Plates and Rings", https://www.codecogs.com/page/1227/v/3537 (freely supported edge, maximum at centre). For nu = 0.35 that is 1.256 p (R/h)^2, which is 1.68 times the clamped edge stress.
- **The pass benchmark (h = 8 mm) gives 4.81 MPa under simply supported conditions, above the 3.75 MPa allowable, so it FAILs.** About h = 10 mm is needed (3.08 MPa).
- Fix: use the larger of the clamped and simply supported stresses, or the plate FEA with the bolt circle modelled.

**R08 Hoop stress and pressure allowable: AWC, blocking (dangerous as written)**
- Arithmetic checked (2.0, 6.0 and 0.33 MPa).
- Shigley and the Cambridge Lamé notes are consistent. 49 CFR 192.121 confirmed: "DF = Design Factor, a maximum of 0.32", and 0.40 for listed PE.
- "Sustained pressure longer than 1 hour: guidance only" is the core problem. Most housings hold pressure for hours, so in the normal use case R08 can never fail a part. Replace it with SS-03 critical k_c (0.075 or 0.05 of the design strength, Z strength across layers). That is far stricter than DF 0.25 and correct for a permanent load.
- Note the 49 CFR factor is applied to *long-term* hydrostatic strength. Using it as an anchor for short-term printed strength is a weak analogy.
- Always use Lamé. It is exact for every thickness. The thin-wall form with d_i understates the bore stress (by about 5 % at t/r = 0.1), and there is no reason to switch formulas.

**R10 Burst speed: AWC**
- Arithmetic checked: bore stress 2.85 MPa, n_burst 22,940 rpm, margin 2.29; 25.6 MPa, 15,300 rpm, 0.77; solid 5.69 MPa and 11.4 MPa with the bore. Formulas confirmed in CodeCogs page 1226 (solid disc maximum at centre). 14 CFR 33.27 "will not burst when operated in the engine for 5 minutes" confirmed.
- Missing:
  1. Sustained centrifugal stress for running over 1 h must also meet SS-03 critical k_c.
  2. Start-stop cycles count as fatigue (SS-10).
  3. The R13 design value statistic is weak (see R13).
- With coupons the stress factor is 2.25, against SS-09's 4.0 for critical consequence. Resolve as in the defaults table.

**R11 Bearing L10: AWC**
- Arithmetic checked: 3.375 x 10^6 million revolutions giving 2.81 x 10^6 h, and 216 million revolutions giving 180 h. The NSK TI/E/0102 a1 values confirmed (0.64 at 95 %, 0.25 at 99 %).
- Add a static load check (P0 <= C0 / s0, with s0 of at least 1.5 for shock) for impacted rotors.
- The real limit in printed housings is seat creep and seat temperature. Link to SS-02 (seat temperature at or below T_L) and SS-07.

**R12 Critical speeds: AWC**
- Arithmetic checked: k = 2.03 x 10^6 N/m, n_c 30,400 rpm; k = 2.85 x 10^5 N/m, n_c 11,400 rpm. Union College method cited.
- **Source context:** the Turbomachinery Magazine article gives "20 percent above ... (30 percent if the pump might ever actually run dry)" as API 610's definition of a *classically stiff* rotor, for which a lateral analysis may be waived. It is not a required separation margin. The number is still a reasonable screening margin, but label it that way.
- **False confidence:** printed bearing housings are soft. They are in series with the shaft, and the rule only includes them "if known". As an illustration (my assumption, not a measurement): two housings at 1 x 10^5 N/m each drop the 8 mm shaft benchmark from 30,400 to about 9,100 rpm, *below* the 10,000 rpm operating speed. Without a housing stiffness, report n_c as NOT ASSESSED for printed housings, or require a run-up test with vibration measurement.

**R13 Tensile coupons: AWC**
- ISO 527-2 type 1A/1B and the 1 mm/min modulus speed match the iTeh preview cited. The Laureto and Pearce paper could not be opened (bot block), so I did not check that claim.
- Arithmetic checked: mean 18.0, s 3.54, mean - 2s = 10.9, CV 19.6 %.
- Mean minus 2s from five specimens is not a lower bound. A one-sided normal tolerance limit (90 % coverage, 95 % confidence) uses k = 3.41 for n = 5, giving **6.0 MPa**, not 10.9 MPa. Use S_design = min(lowest value, mean - k(n) x s) with tabulated k (n = 5: 3.41; n = 10: 2.36). Or keep 2s but say plainly that it is a median-type value and keep the R15 and R16 tests mandatory.

**R15 Overspeed proof: AWC**
- 14 CFR 33.27 and the Power Engineering and Test Devices practice are as cited.
- Printed plastics can be damaged by the proof test itself (creep and crazing during a 5 minute hold at 1.44 times stress). Add:
  1. a post-test dimensional and visual acceptance (already present in part), plus a check that OD growth does not continue during the hold;
  2. a recommendation to burst-test one sacrificial copy from the same spool and profile, so that the real margin is known and not just "survived 1.2 x".
- Scope the result to the tested part and spool.

**R16 Hydrostatic proof: AWC**
- GS4 confirmed: 3 mm mild steel plate, relief valve, raising in stages, leak test at or below 10 % of maximum rated pressure. Stored energy formula arithmetic correct: 202 J at 3 bar absolute.
- The rule says compute at *test* pressure. At the 1.5 x proof (3 bar gauge, 4 bar absolute) air stores **327 J**, not 202 J. Fix the benchmark.
- Water: P^2 V / (2K) = 0.02 J, which supports "well under 1 J" (now calculated, not just estimated).
- "Pneumatic proof ... if the user insists": the engine should refuse to generate a pneumatic proof plan for printed housings and point to GS4 paragraph 15.

**R17 Containment: AWC**
- Arithmetic checked: 0.110 kg disc, 676 J, 225 J per fragment; 33.4 J. NASA tri-burst method confirmed ("three segments ... no energy dissipation"). It is conservative, because a 120° sector carries only about 61 % of its share as translational energy.
- The 10 J threshold implies "below 10 J no metal guard is needed". A 1 g fragment at 5 J moves at 100 m/s, which is enough to destroy an eye. Change: every rotor needs a guard in the plane of rotation and eye protection for anyone present. 10 J and 100 J only escalate the guard *type* (metal, then engineered). The engine must never print "containment not required".
- Report tip speed as well (150 mm at 20,000 rpm is 157 m/s). It reads more intuitively than energy.

---

## 4. Source truth: spot-check results

### 4.1 Sources opened and confirmed (the number claimed is in the source)

Ticona, Designing With Plastic (Table 7.01; HDT modulus 35,200 / 140,800 psi; shear = half tensile; direct shear; corner radius and K_t 1.5 / 3.0; impact at the lowest temperature). Ezeh and Susmel 2019 (0.1 x UTS at 2 x 10^6, PS > 90 %). Polymers 18(2) 302, 2026 (ASA 25 %, PC 7 %, PA12 17 %, R = 0.05, staircase). Waseem et al. 2020 (2.103 h at 15 MPa). Amza et al. 2021 (3.3 % / 11.5 %; UV -5.3 % / -36 %; 62.92 mm^2). PrusaSlicer 2.6.0 profile (15 / 10 / 20 s, 15 mm/s). Bambu fdm_filament_pla.json (4 s). Prusa KB Layers and perimeters (three quotes). Prusa KB Modeling (0.3 mm, 0.2 mm). CNC Kitchen PLA/PETG/ASA (73/40 kg, 55/46/29 %, impact 5/8.6/18). CNC Kitchen heated chamber (39/21/23/29 MPa; PC Blend 65/72/77 %). Polymaker ASA TDS (Tg, HDT, Z/XY 32/43.8, elongation, 70 °C environment). Polymaker PA12-CF TDS (dry and wet values). Ultimaker PETG TDS (38.5 ± 1.4 vs 19.0 ± 6.4). SD3D PLA (HDT 49 °C, Tg 57 °C, CTE 41 x 10^-6, 2.3 GPa). Ng and Susmel 2020 (L = 4.1 mm, ±20 %, flat only). Bayer snap-fit guide. Fictiv (50 % for Z). Hubs threaded fasteners (wall = d, 0.2 mm nut offset, no threads below M5). Hubs FDM (5 mm bridge, 45°, pins under 5 mm weak, 45° chamfer). 3DJake CNC Kitchen insert table. EJOT PT flyer. ISO 1940-1 (DCMA). NSK TI/E/0102. NASA CR-2000-210508. 14 CFR 33.27. 49 CFR 192.121. HSE GS4. Parker ORD 5700 (30 % static squeeze, 60 to 85 % fill, 10 % void, 5 % stretch). CodeCogs rotating disc. Wierzbicki LibreTexts plate ratio. Szczech and Sikora 2024.

### 4.2 Mismatches and mislabels

| # | Rule | Claim in sheet | What the source says | URL |
|---|---|---|---|---|
| 1 | MF-01, MF-07 | 26 mm bearing in ASA, -0.1 mm pushed in by hand (support for the press band) | The bearing was a *plastic and glass igus* bearing, printed on a Stratasys F170 at 0.254 mm. It does not represent steel bearings on hobby printers. | https://uoy.atlassian.net/wiki/spaces/TSS/pages/286918165/3DP+Tolerances+and+Fits |
| 2 | MF-18 | FAIL for PLA (Hubs names nylon 12 and flexibles only) | Hubs neither recommends nor rejects PLA (a PLA hinge appears in a caption). The FAIL is author judgement. | https://www.hubs.com/knowledge-base/how-design-living-hinges-3d-printing/ |
| 3 | R12 | API 610: first critical 20 % above MCS (30 % dry) as a design limit | The article gives this as the "classically stiff" definition, which allows a lateral analysis to be waived. It is not a separation-margin requirement. | https://www.turbomachinerymag.com/view/how-rotordynamics-influences-pump-selection |
| 4 | SS-04 | Modulus 595 to 1051 MPa at 40 to 100 % infill, VERIFIED | The tensile strengths are stated as control values. The moduli appear only in the Discussion and are not labelled control. The data are for whole specimens, so they do not verify the core-only model. | https://mdpi.com/2073-4360/16/15/2228/html |
| 5 | SS-16 | PA12-CF wet: E x 0.92, strengths unchanged | XY E is 0.92, but **Z E 1801 to 1520 = 0.84**, and Z strength 43.3 to 42.0. The values are after 3 days, not at equilibrium (about 1.5 %). | https://cdn.shopify.com/s/files/1/0603/6609/files/PolyMide_PA12_CF_TDS_V5.1.pdf |
| 6 | SS-06, SS-03 | Preload loss 3.3 % / 11.5 % | The paper measured *untightening torque* and equates it with clamp force. That is a proxy, not measured preload. | https://www.ebi.ac.uk/europepmc/webservices/rest/PMC8659210/fullTextXML |
| 7 | R07 | Simply supported plate stress "could not be read", so the clamped stress is used | Openly available: sigma = 3 (3 + nu) p R^2 / (8 t^2), maximum at the centre. The decision to use the clamped formula is non-conservative. | https://www.codecogs.com/page/1227/v/3537 |
| 8 | R03 | Leakage data | Data correct. The paper does not state a perimeter count, and it proposes a 2.5 Pa/s acceptance criterion that the sheet omits. | https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-00f6f599-befb-4631-8642-a05f1e809343/c/Szczech_Sikora_2024.pdf |
| 9 | MF-03 | M8 row identical to M6 for L, D1, W | L and D1 match, but D3 is listed as 9.7 mm (with an 8.7 mm OD, so the row is internally impossible). Omitting M8 is still right. | https://3djake.com/cnc-kitchen/threaded-inserts-set-standard |
| 10 | SS-01 | CNC Kitchen Z/XY ratios VERIFIED as material ratios | These are hook (structural bending) tests, not tensile coupons. HANDBOOK. | https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament |
| 11 | R13 | Laureto and Pearce 47.9 % | Could not open (bot block). **Not checked.** | https://hal.archives-ouvertes.fr/hal-02111380/file/Anisotropic_Mechanical_Property_Variance.pdf |

### 4.3 Headline labels that overstate confidence

- **SS-04, SS-08, SS-10, SS-12, SS-16** are headlined VERIFIED, but each contains author-chosen factors that fail parts (zero core; the 0.85 and 0.75 knock-downs; PETG, ABS and PA12-CF k_f; 0.64 applied to other materials; neat PA12). They should be HANDBOOK, with the judgement items under F1.
- **MF-03** is VERIFIED, but its hole tolerance band (UNVERIFIED) fails parts.
- **MF-15** is HANDBOOK, but its fail limit (SF 1.0 on raw yield) is the author's own.
- **R02** applies the 25 % CAD share (UNVERIFIED) as a limit.

---

## 5. Cross-sheet conflicts

| # | Item | SS sheet | MF sheet | R sheet |
|---|---|---|---|---|
| C1 | Press-fit hoop allowable (PLA) | SS-07: k_c x sigma_d = 6.5 MPa | MF-15: raw 50 MPa / SF 1.0 = 50 MPa | not covered |
| C2 | Strength basis | SS-08: 0.85 x TDS | MF-15: raw TDS; MF-12: raw TDS strain | R13: user coupons only, otherwise "not a pass" |
| C3 | Short-term SF, critical consequence | SS-09: 4.0 | MF-15: 1.0 | R08: 4.0 (DF 0.25); R10: 2.25 on stress with coupons |
| C4 | Sustained load / creep | SS-03 applies to any load over 1 h | MF-15 and MF-07: none | R08: sustained pressure guidance only; R10: none for running rotors |
| C5 | Bolt torque factor K | SS-06: 0.3 | MF-16: 0.2 | R06: K unspecified |
| C6 | Bearing stress under head | SS-06: 0.8 x sigma_XY,d (fails) | MF-16: 0.5 x compressive yield (guidance) | |
| C7 | PLA thermal ceiling | SS-02: HDT 55 - 15 = 40 °C | | R01: HDT 49 - 10 = 39 °C |
| C8 | PLA modulus | 2200 MPa | 2200 MPa | 2300 MPa |
| C9 | User coupon design value | SS-08: mean - 2s | | R13: min(lowest, mean - 2s) |
| C10 | Calibration state | | MF-01/MF-17: runs on defaults, `uncalibrated` WARN | R04: fits NOT ASSESSED until coupon logged |
| C11 | Extrusion line width | | 1.125 x nozzle (0.45 mm) | R03: 0.4 mm lines |
| C12 | Thermal effects on fits | SS-13 derates stiffness | MF ignores temperature | R01 includes CTE |
| C13 | Snap fit held deflected | SS-07 (stress, k_c) | MF-12 (strain on assembly only) | |

---

## 6. Consolidated defaults (one value per item)

| Item | Value to implement | Reason |
|---|---|---|
| Material data source | One table owned by SS-08 for all three sheets | Removes C2, C7 and C8. |
| Design strength without coupons | SS-08: 0.85 x lowest flat printed TDS (0.75 if the TDS was printed in a heated environment; 0.75 x filament or moulded) | Conservative and already implemented in SS-08. The ASA/PC chamber caveat is added. |
| Design strength with coupons | min(lowest result, mean - k(n) x s), with k(5) = 3.41, k(10) = 2.36 (one-sided, 90 % / 95 %) | Mean - 2s from five bars is not a lower bound (R13 benchmark: 6.0, not 10.9 MPa). |
| Short-term SF | 2.0 non-critical, 4.0 critical; x 1.5 in direct shear | Ticona Table 7.01 (verified). |
| Rotors and pressure parts | Treated as critical consequence: stress factor 4.0 (speed margin 2.0) on design strength. May drop to 2.25 (speed margin 1.5) **only** with R13 coupons **and** a logged R15/R16 proof test. | Reconciles SS-09, R08 and R10. Keeps the R sheet's coupon incentive. |
| Sustained load over 1 h | SS-03 k_c everywhere, including running rotors, held pressure, press fits and held snaps. Critical k_c for rotors and pressure parts. | Closes C4. The Waseem data show printed PLA rupturing in hours at 30 % of UTS. |
| Press-fit hoop allowable | SS-07: k_c x sigma_d x f_T, with Z strength for horizontal-axis pockets and upper-bound E | Replaces MF-15 (C1). |
| Fatigue k_f, no data | 0.07 (lowest measured, PC); PLA 0.10 at PS 90 % | 0.10 is above the PC measurement, so it is not conservative. |
| Bolt torque factor K | 0.2 for crush and bearing-stress checks; 0.3 for friction-capacity checks | Lower K gives higher preload (worse for crush). Higher K gives lower preload (worse for slip). Each check uses its conservative end. |
| Bearing stress under head | 0.8 x sigma_XY,d x f_T, labelled judgement (HOLD) | One rule (SS-06). PLA survived about 45 MPa in Amza, so 34.6 MPa is conservative. |
| PLA loaded ceiling | 35 °C generic (lowest opened HDT 49 °C minus 15 °C); 40 °C if the filament's 0.45 MPa HDT is at least 55 °C | Applies SS-02's own "lowest HDT" rule. Supersedes R01's HDT minus 10 °C. |
| Thermal ceiling formula | SS-02 T_L for every sheet | One number per material. |
| Modulus | Table value (lower) for deflection, buckling and critical speed. 1.5 x table value (or coupon) for strain-controlled stress. | F4: low E is non-conservative where displacement is imposed. |
| Poisson's ratio | 0.35 | All three sheets agree. |
| Z/XY ratio without coupons | SS table r_Z (PLA 0.55, PETG 0.45, ABS 0.55, ASA 0.30, PA12 0.60, PA12-CF 0.55, PC 0.65, TPU 0.30) | Low end of measured range. Consistent with the Ultimaker PETG (0.41 to 0.49) and Laureto (0.52) figures. |
| Extrusion width | From G-code. Default 1.125 x nozzle. | Fixes C11. |
| Calibration state | Default `uncalibrated` with MF-17 tolerances. A logged R04 coupon sets `calibrated` and replaces offsets. R04 is mandatory only for R rules. | Resolves C10 without making MF fits unusable. |
| Thick-wall stress | Lamé for every thickness | Exact. No switch needed. |
| Cover plate stress | max(clamped edge, simply supported centre = 3 (3 + nu) p R^2 / 8h^2) | R07 as written is non-conservative. |
| Unbalance grade | G 6.3 default, G 2.5 above 10,000 rpm or turbine/compressor duty | ISO 1940-1 (verified). The switch speed is judgement. |
| Critical speed margin | at least 1.2 x MCS (1.3 x dry), screening only; NOT ASSESSED without housing stiffness | R12 context and printed housing compliance. |

---

## 7. Gaps: failure modes no sheet covers

1. **Buckling.** Linear static FEA does not flag it. Slender printed struts, thin shells and ribs in compression with E around 1.5 to 2.5 GPa and a lower Z modulus buckle well below their strength. Add Euler and shell-buckling checks (or linear buckling analysis) with lower-bound E and the SS-13 derating.
2. **Printed plain bearings and sliding surfaces.** Pins in printed bores, printed pulleys and bushings are among the commonest maker parts. There is no PV (pressure x velocity) or wear or heating limit. Add at least a PV screen per material, with source.
3. **Superposed stresses.** Press-fit residual hoop stress plus service load, bolt clamp plus bending, and centrifugal plus thermal stress. No rule says how to combine them. Require the engine to add assembly stresses to service load cases.
4. **Low-cycle fatigue from 10^3 to 10^4 cycles** (daily-use latches, pedals, tool handles). See SS-10.
5. **Torsion and keys in plastic.** Printed shafts in torsion, D-flats and hex bores crushing under drive torque (R06 requires positive drive but never checks its bearing stress).
6. **Shock and dynamic load factors.** Drop, slam, start-up torque. SS-11 is flags only.
7. **Thermal cycling** of mixed steel and plastic assemblies (fits, preload, stack-up) between the declared minimum and maximum temperatures.
8. **Large deflection and contact non-linearity** for flexures, TPU and clips beyond small strain (named in "not testable", but the engine should detect when deflection exceeds about half the thickness and stop the linear verdict).
9. **Resonance of non-rotating mounts** next to motors, fans and pumps (R12 covers only the rotor).
10. **Prohibited and out-of-envelope applications.** No sheet lists uses for which the tool must refuse a PASS whatever the numbers. See section 9.

---

## 8. Recommended implementation order (first 10)

Ranked by value to a maker multiplied by confidence of the rule after the changes above.

| Order | Rule | Why first |
|---|---|---|
| 1 | SS-08 design strength + single material table | Foundation. Every strength rule depends on it, and it removes C2, C7 and C8. |
| 2 | SS-02 service temperature ceiling | Cheap, high-value, and stops the commonest PLA failure (cars, sun, motors). |
| 3 | SS-01 interlayer tension | The commonest structural failure. The engine already computes sigma_zz. |
| 4 | MF-01 fit clearance | The commonest functional failure. Geometry is exact. HANDBOOK bands. |
| 5 | MF-02 clearance holes and counterbores | Verified ISO tables, trivial to implement, catches binding screws and proud heads. |
| 6 | MF-03 heat-set insert boss | Verified maker table. Inserts appear on nearly every functional enclosure. |
| 7 | SS-04 perimeter and infill model | Removes the largest false PASS (solid model of a 2-wall, 20 % part). Ship it with the core fix. |
| 8 | SS-03 sustained load (extended per C4) | A static pass is not a pass for anything that hangs, clamps, presses or spins. |
| 9 | R14 FEA credibility gate | Blocks passes on unconverged or singular results. It never fails a part, so false alarms cost nothing. |
| 10 | R17 stored energy and guarding statement | One line of arithmetic, with the largest effect on user safety behaviour. Ship it with the "never containment" wording. |

Next in line: MF-06, MF-07 (with SS-07), SS-05 (without TCD), MF-12, MF-09, R10 (gated by R13 and R15).

The three blocking rules (MF-15, R07, R08) must not be built in their current form. Build them with the fixes, or not at all.

---

## 9. Hard limits the tool must state to users

Show these on every report that touches the relevant area, in plain words and not in a footnote:

1. **A PASS means "no rule found a problem with the inputs given". It does not mean "safe".** Every allowable here is a preliminary design value (Ticona says so of its own table). Only a physical test of the printed part proves it.
2. **Printed housings, covers and guards are never containment.** A rotor of any energy needs a guard in its plane of rotation and eye protection for anyone nearby. The tool never says containment is not required.
3. **Never proof-test or leak-test a printed pressure part with compressed gas by hand.** Use water, a relief valve, remote operation and an enclosure (HSE GS4).
4. **The tool assumes your declared duty.** If you did not declare temperature, load duration or consequence of failure, it assumed 23 °C, short-term load and non-critical failure, and the verdict is only valid for those.
5. **Layer bonding on your printer, with your filament on that day, is not known to the tool.** Z strength can vary by a factor of two between printers and settings. Only coupons from your printer and profile narrow this.
6. **Creep, fatigue beyond the stated cycle counts, UV over months, moisture, chemicals and impact energy are not predicted.** Where the tool flags them, it cannot clear them.
7. **Pressure equipment above 2 bar gauge, flammable, toxic or hot media, and rotors above 150 mm or 20,000 rpm are outside the tool.** It will not assess them.
8. **Life-safety uses are outside the tool whatever the numbers:** lifting and overhead loads above people, climbing and fall protection, PPE, child-restraint and toy safety, vehicle steering, braking and suspension, medical devices, and any part that contains or directs pressure in a weapon or projectile system. The tool must refuse a PASS for these.
9. **A balanced CAD rotor is not a balanced printed rotor, and a CAD fit is not a printed fit.** Measure before first spin or first pressure.
10. **Legal compliance** (pressure equipment, machinery and product safety regulations) is not assessed.

---

*End of review. No rule sheet was edited. Nothing was committed.*
