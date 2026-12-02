# Rule sheet template (test charter)

Purpose: decide WHAT the cadqa inspection engine must test for one discipline. No code. Rules only.

Audience: 3D printer makers, metal fabricators, mechanical engineers. Plain language, UK English, no em dashes.

## Header
- Discipline:
- Author persona:
- Scope (what processes and part types this covers):
- Out of scope (state it plainly):

## Rules
Give 10 to 18 rules, the ones a senior practitioner would insist on. Order by how often the failure happens in real workshops. One block per rule:

### <ID> <short name>
- **Failure prevented:** one line, the real-world consequence.
- **Check:** what is measured on the CAD model or simulation, precisely enough that a programmer can implement it.
- **Limit:** a number or formula, with units. If it depends on material, thickness or machine, give the formula and a default table.
- **Source:** title, publisher or standard number, and URL you actually opened. State the confidence: VERIFIED (you read the limit in the source), HANDBOOK (widely published design-guide value, source opened), or UNVERIFIED (could not open a source).
- **Severity if violated:** Critical / Major / Minor, with one line of reasoning.
- **Inputs needed:** what the user must supply (material, thickness, tool, load). If absent the check reports NOT ASSESSED.
- **Measurable from CAD alone?** yes / partly / no, and what is needed otherwise.
- **Benchmark part:** a simple part with a known answer that proves the check works (a passing case and a failing case, with dimensions).

## Not testable by this engine
List important things in this discipline that a CAD-plus-simulation tool cannot honestly judge, so the report can say NOT ASSESSED instead of implying coverage.

## Top five
The five rules to implement first, by value to a workshop.

Rules for authors:
- Verify every limit with WebSearch / WebFetch. Never state a number from memory as VERIFIED.
- Many standards are paywalled. Then cite an openly readable handbook, university note or manufacturer design guide and mark HANDBOOK. Never invent a clause number.
- If sources disagree, give the range and say which you chose and why.
- A rule you cannot source is still listed, marked UNVERIFIED. It will be guidance only and can never fail a part.
