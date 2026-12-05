# Shared research publisher parent resolution

Version 1.0.2 records the resolver, the verification evidence and the outstanding deployment step.

When a new concept needs a parent in a legacy tree, `resolve_mongo_parent` walks its MongoDB ancestors from nearest to farthest. For each ancestor it tries the stable concept ID, then the exact title of a legacy entry without a stable ID, then an alias of such an entry. Title and alias comparisons ignore case. Multiple distinct titles at the selected match level raise an ambiguity error, including when two entries claim the same stable ID. [https://github.com/mithudso/llms-explorer/blob/main/scripts/codex_dr_artifacts.py](https://github.com/mithudso/llms-explorer/blob/main/scripts/codex_dr_artifacts.py)

Two regression tests reproduced the title collision and duplicate-ID problem on the previous implementation. Both passed with the repair. The four-module test run selected `test_codex_research_skills`, `test_research_artifact`, `test_research_library_coordination` and `test_research_transaction`. It passed 173 tests and 12 subtests. [https://github.com/mithudso/llms-explorer/tree/main/tests](https://github.com/mithudso/llms-explorer/tree/main/tests)

The private repair checkpoint records each input tree's SHA-256, the comparison counts and the two changed matches. The repair resolved two previously blocked lineages on each installed tree. The other 30 of the 32 lineages produced their previous results on each tree.

## Next action

Activate the merged resolver in the configured publisher checkout, preserving active jobs, generated changes and queue holds. Resume the blocked publication at its original input revision. Verify that the publisher reused the accepted evidence review and placed the concept under the intended parent in both trees. Record the publication and subsequent keyword and semantic indexing receipts in the commissioned research run as each finishes.
