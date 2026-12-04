# Public historical regression cases

These are independently authored reproducing tests for documented upstream bugs.
Case manifests pin buggy and fixed commits; fixed revisions are controls and are
never supplied to the repair model. The original all_unique case is a development
case. The other three are held out from model-feedback tuning in this iteration.

Source excerpts, diffs and test logs retained in public evaluation artifacts may
contain code from [more-itertools](https://github.com/more-itertools/more-itertools).
That upstream code is Copyright (c) 2012 Erik Rose and distributed under the MIT
license reproduced in [MORE_ITERTOOLS_LICENSE.txt](MORE_ITERTOOLS_LICENSE.txt).
BugTrace's own license does not replace that upstream notice.

Run the allowlisted cases with `scripts/test_public_case.py --case <case-id>` or
the sequential comparison with `scripts/evaluate_public.py`. See
[the evaluation guide](../../docs/REPAIR_IMPROVEMENTS.md) for commands and limits.
