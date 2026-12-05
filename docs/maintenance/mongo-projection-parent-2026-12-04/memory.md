# Shared research publisher parent resolution

Version 1.1.0 updates version 1.0.2 with verified parent identities, deployment results and corrections to five earlier placements.

## Parent selection

The publisher walks the new concept’s MongoDB ancestors from nearest to farthest. At each ancestor it checks the native concept ID. For a parent marked complete and verified under evidence contract version 4 or later, it also checks the ID assigned to that parent in the publication tree. New completion records carry this ID from the verified canonical document. For older verified records the service recovers it from the canonical artifact pinned by the completion record. [https://github.com/mithudso/llms-explorer/pull/441](https://github.com/mithudso/llms-explorer/pull/441)

If the IDs find no owner, the publisher checks legacy entries without a stable ID for an exact title, then an alias. Title and alias comparisons ignore case. If a match at the selected level belongs to multiple distinct titles, publication stops with an ambiguity error. If no ancestor matches, the new concept goes at the tree root. A repeat publication preserves a concept’s current tree placement. [https://github.com/mithudso/llms-explorer/pull/440](https://github.com/mithudso/llms-explorer/pull/440)

## Deployment and live verification

The title repair resolved two previously blocked matches in each of the two installed trees. The other 30 of the 32 lineages tested produced their previous results in each tree. The two regressions reproduced the earlier title collision and duplicate-ID issue. After the repair, the four-module regression suite passed 173 tests and 12 subtests. The repair checkpoint retained the input tree hashes and the comparison results. A previously blocked publication resumed at its original input revision, reused its accepted evidence review and completed under the intended parent in both trees.

Release 0.2.14 loaded the verified-ID repair from the merged source. The deployment check reopened the six commissioned research runs at their saved revisions. A new canonical publication recorded its projected concept ID and attached to its verified immediate parent in both trees. The generated reader graph and Markdown download showed that placement. [https://github.com/mithudso/llms-explorer/commit/ec44b9526f5aef8a0aaf9f1a2edb64d0ecafd32b](https://github.com/mithudso/llms-explorer/commit/ec44b9526f5aef8a0aaf9f1a2edb64d0ecafd32b)

The placement audit examined 26 previously published subjects in two trees. Five placements across four subjects had missed a parent that was already verified when the publication ran. A reversible transaction corrected those links and their reciprocal child lists. The seven affected rows read back as expected, and the other 6,451 rows matched their preimages. The next publication refreshed the corrected repository link in the generated reader graph. All 155 protected queue entries in the six research scopes retained their revisions, statuses, stop flags and scoring metadata.
