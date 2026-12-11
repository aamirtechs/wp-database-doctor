# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Let the empty-but-large threshold come from a flag

Title: Add a --empty-large-mb flag

Description: Add a `--empty-large-mb` flag taking the
total size in MB above which a table with zero rows
counts as empty but large, defaulting to 1, so a site
owner with legitimately empty tables can raise it
instead of living with the error. The check keeps its
strict boundary: a table with zero rows and exactly
the threshold passes, 0.01 MB over fails. A value of
0 means any zero-row table with any size at all fails.

Difficulty: Easy

Acceptance criteria: the sample file with
`--empty-large-mb 2` shows 27 findings, 18 errors,
and 9 warnings, with empty but large at 0, since
wp_old_plugin_data totals 1.6 MB; the default run is
unchanged at 28 findings; the README flags table
and CHANGELOG gain the new flag; a test checks both
cases.

## 2. Show total size by plugin

Title: Add a per-plugin size summary

Description: Add a per-plugin size summary after the
largest-tables table, grouping the non-core tables
by their plugin prefix (the same prefix the orphan
check uses) and showing each group's table count
and total size in MB, largest group first, so a site
owner can see at a glance which plugin owns the
bloat. Core tables are grouped under `core`. The
summary appears in text output and in JSON as
`plugin_sizes`, a list of objects with `plugin`,
`tables`, and `total_mb`.

Difficulty: Easy

Acceptance criteria: the sample file shows the
actionscheduler group at 184.00 MB over 2 tables
and the woocommerce group at 152.00 MB over 2
tables; the clean file shows one `core` group at
172.40 MB over 12 tables; a table with no plugin
prefix match still appears under its own prefix; a
test checks both files.

## 3. Warn on index-heavy tables

Title: Flag tables whose index is larger than their data

Description: Add an `index-heavy` warning for a table
whose index size is larger than its data size, so a
table that costs more to index than to store is easy
to spot and check for redundant indexes. The finding
names both sizes. A table with equal data and index
sizes passes, since the index is not larger than the
data. A table with no index size recorded is skipped.

Difficulty: Easy

Acceptance criteria: a test builds a CSV with one
table holding 1.00 MB of data and 2.00 MB of index
and checks it gets one index-heavy warning naming
both sizes; the same table with 2.00 MB of data and
2.00 MB of index gets none; the sample file counts
are unchanged, since no sample table has an index
larger than its data; the README checks table and
CHANGELOG gain the new rule.

## 4. Let the site prefix come from a flag

Title: Add a --prefix flag

Description: Add a `--prefix` flag taking the site
table prefix explicitly, for example `wp_` or
`mysite_`, so a site owner can pin it instead of
relying on auto-detection from the core tables in
the export. When the flag is given it replaces
auto-detection everywhere the prefix is used: the
core table check, the orphan check, and the
duplicate prefix check. The value is used as-is,
including its trailing underscore.

Difficulty: Easy

Acceptance criteria: the sample file with
`--prefix wp_` gives identical counts to the
default run; a CSV with mysite_ core tables and
`--prefix wp_` reports 12 missing-core errors,
since no table matches the wp_ prefix; the README
flags table and CHANGELOG gain the new flag; a
test checks both cases.
