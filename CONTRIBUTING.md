# Contributing

Two rules, both required for a pull request to be merged:

1. **Every new check needs two fixture tests.** One on a known-good model that must pass, and one on a deliberately
   defective model that must fail (or warn) for the right reason. Add them to `cadqa/tests/` so `cadqa selftest`
   runs them.
2. **Every engineering rule needs a cited source.** Any limit, formula or default value (minimum wall, overhang angle,
   safety factor, material property) must cite where it comes from: a standard, a datasheet, a design guide or a
   textbook, with a link or reference that a reviewer can open. If a value is an assumption, label it as one in the
   code and in the report.

Keep the language in reports and docs plain, in UK English, with no hype.
