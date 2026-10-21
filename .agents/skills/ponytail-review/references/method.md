# The ponytail method

The six things to look for and the rules a finding has to pass. Shared by
`ponytail-review` (one change) and `ponytail-audit` (a whole repo); the only
difference between them is scope, which each skill's own sections define.

Order of importance: correct, safe, holds under load, tested, fast, lean.
Lean still matters: every extra line must be read, tested and fixed later.

## Look for

1. **Bug:** wrong result, crash, missed edge case (empty, zero, last item,
   rounding, time zones), a caller broken by the change, a fix applied in one
   caller while the shared function stays broken, callers that disagree with
   what a function returns, the same rule applied differently in two places.
2. **Risk:** security holes (injection, weak randomness, secrets, missing
   checks on input from users), data loss (errors swallowed, writes in the
   wrong order, no transaction).
3. **Scale:** fine for one user, wrong for many: check-then-write races, the
   same work done by every process, memory or lists that only grow, a query
   per item, O(n^2) on big input, per-process state that must be shared.
4. **Missing test:** risky logic (a branch, a parser, money, security, data
   writes, a bug fix) with no test that fails when it breaks. One good test,
   not coverage.
5. **Speed:** big slowdowns are problems. Small wins (work repeated in a hot
   loop) are suggestions; some software counts every millisecond.
6. **Lean:** code that should not exist or should be smaller.
   - delete: dead code, unused options, flags and config, speculative features
   - reuse: the repo already has this helper (name the path); two helpers doing
     the same thing (keep one)
   - stdlib / native: the standard library or platform already does it; a
     dependency doing what a few lines or the platform can do
   - yagni: abstraction with one implementation, factory with one product,
     wrapper that only passes calls through, config nobody sets
   - merge: near-copies that must change together
   - split: one function or class doing several unrelated jobs, so it is hard
     to read or test. Split by job, never by line count, and never into helpers
     that exist only to make a function shorter.

## Check before you report

- Every finding needs a concrete case: "this input or situation leads to this
  wrong result". No case, no finding.
- Re-read the lines and confirm: the caller exists, the value can really be
  empty, the code really is unused. Before calling code unused, grep the whole
  tree, including tests, fixtures, config, and string or dynamic references.
- A shortcut marked with a `shortcut:` (or older `ponytail:`) comment that
  names its limit is a decision, not a finding, unless the expected load
  already crosses it.
- Propose the smallest fix that works. Prefer fixes that delete code. Never add
  layers, frameworks or config the problem does not need.
- No style taste, no "consider", no vague worries.
