# wp-database-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-database-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-database-doctor/issues)

A zero-dependency Python CLI that audits a
WordPress database tables CSV export for the
table problems that WordPress database cleanup
guides flag: tables over a size cap, tables with
overhead above a cap, tables whose index is
larger than their data, MyISAM tables, orphaned
tables whose name prefix matches no active
plugin, tables with zero rows but size above a
cap, tables not optimized in a long time, missing
core tables from the WordPress 12-table default
set, duplicate table prefixes, tables whose
collation differs from the site default, plus bad
data. It also prints a largest-tables table
ranked by total size and a total database size
summary, so a site owner can see which tables to
look at first before anything is deleted.

WordPress powers about 39 percent of all
websites, and a default install has 12 tables,
but a store with a page builder, an SEO plugin, a
form plugin, and a backup plugin can easily have
40, and the cleanup guides flag orphaned postmeta
rows, expired transients, and WooCommerce Action
Scheduler tables as the quiet growers. A single
2 MB autoloaded option is worse than a 2 MB
rarely queried table because it loads on every
request, and the same logic applies at the table
level: a bloated postmeta or sessions table slows
every page, while a leftover table from a removed
plugin just sits there taking up backup space.
WP-Optimize and WP-Sweep clean tables live inside
WordPress, WP-CLI lists table sizes but never
judges them, and wp-autoload-doctor covers
wp_options rows while wp-revision-doctor covers
revisions, neither covering the whole table
inventory, so this tool audits the tables export
offline, before anything is touched, and ranks
which tables are the problem.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-database-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_database_doctor.py examples/sample.csv --active-plugins examples/active-plugins.txt
```

## Input format

A CSV export with a header row, one row per table.
Columns used: `table` (or `table_name`, `name`),
`rows` (or `row_count`, `row count`), `data_mb`
(or `data_size_mb`, `data size`, `data_size`,
`data`), `index_mb` (or `index_size_mb`,
`index size`, `index_size`, `index`),
`overhead_mb` (or `overhead`), `engine`,
`collation`, `last_optimized` (or `optimized`,
`last_checked`, `last optimized`, `last checked`,
`optimized_date`, `checked_date`,
`last_optimized_date`), and `plugin_owner` (or
`plugin`, `owner`). Extra columns are ignored, so
a full tables export works as-is. A UTF-8 BOM
header is handled. Only `table` is required; the
other columns are optional, and the checks that
need a missing column are skipped.

Sizes are in megabytes as plain numbers, such as
`96.40`. Row counts are whole numbers. The engine
is `InnoDB` or `MyISAM`, compared
case-insensitively. The last optimized date
accepts ISO 8601 with or without a timezone, plus
common day/month/year forms; a naive date is read
as UTC. A blank last optimized date means the
table has no recorded optimization date, and the
stale check skips it.

## Active plugins file

The `--active-plugins` file lists the plugins
currently active on the site, one per line, such
as `woocommerce` or `rank-math`. Blank lines and
lines starting with `#` are ignored. The sample
file is `examples/active-plugins.txt`:

```
woocommerce
action-scheduler
yoast-seo
rank-math
redirection
```

A table passes the orphan check when its name
prefix or its plugin owner matches an active
plugin entry. Matching is normalized (lowercased,
separators removed): a value matches an entry when
they are equal, when the entry starts with the
value, when the value starts with the entry, or
when the value equals one token of the entry, so
prefix `rank` matches entry `rank-math` and owner
`Yoast SEO` matches entry `yoast-seo`. One
built-in alias exists: prefix `wc` matches entry
`woocommerce`, since WooCommerce creates both
`wp_woocommerce_*` and `wp_wc_*` tables. Without
`--active-plugins` the orphan check is skipped,
not failed.

## Core tables

The WordPress 12-table default set, from a
default WordPress install:

| Table | What it holds |
| ----- | ------------- |
| wp_posts | Posts, pages, and attachments |
| wp_postmeta | Post metadata |
| wp_comments | Comments |
| wp_commentmeta | Comment metadata |
| wp_terms | Terms (categories and tags) |
| wp_term_taxonomy | Term taxonomy links |
| wp_term_relationships | Term to post links |
| wp_termmeta | Term metadata |
| wp_users | Users |
| wp_usermeta | User metadata |
| wp_options | Site options |
| wp_links | Links (legacy, often empty or dropped) |

A core table is present when its name equals the
site prefix plus its suffix, so a site on a custom
prefix still passes: `mysite_posts` counts as
`wp_posts`. A table that merely ends in a core
suffix does not count: `wp_yoast_seo_links` is not
`wp_links` and `wp_backup_posts` is not `wp_posts`.

## Checks

| Rule | Severity | What it flags |
| ---- | -------- | ------------- |
| oversized | error | Table totalling more than `--max-table-mb` (default 100) MB, data plus index |
| overhead | warning | Table with overhead above `--max-overhead-mb` (default 10) MB |
| index-heavy | warning | Table whose index size is larger than its data size |
| myisam | error | Table using the MyISAM engine |
| orphaned | error | Non-core table whose name prefix and plugin owner match no active plugin |
| empty-large | error | Table with zero rows but a total size above 1 MB |
| stale | warning | Table not optimized in `--stale-days` (default 180) days |
| missing-core | error | Core table missing from the export, one finding per missing table |
| duplicate-prefix | error | Core table under a second prefix, one finding per extra table |
| collation-mismatch | warning | Table whose collation differs from `--site-collation` (default utf8mb4_unicode_ci) |
| malformed-row | error | Row with the wrong number of fields, skipped |
| missing-table | error | Row with no table name, skipped |
| invalid-rows | error | Row with a row count that is not a whole number, skipped |
| invalid-data-size | error | Row with a data size that is not a number, skipped |
| invalid-index-size | error | Row with an index size that is not a number, skipped |
| invalid-overhead | error | Row with an overhead that is not a number, skipped |
| invalid-optimized-date | error | Row with an unreadable last optimized date, skipped |

## Example: sample audit

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06 --active-plugins examples/active-plugins.txt
```

```
ERROR [malformed-row] row 26: row has 3 fields but the header has 9, so the row was skipped
ERROR [missing-table] row 27: row has no table name, so it was skipped
ERROR [invalid-rows] row 28: rows 'many' is not a whole number, so the row was skipped
ERROR [invalid-data-size] row 29: data size 'huge' is not a number, so the row was skipped
ERROR [invalid-overhead] row 30: overhead 'lots' is not a number, so the row was skipped
ERROR [invalid-optimized-date] row 31: last optimized date 'not-a-date' is not a readable date, so the row was skipped
ERROR [oversized] wp_posts: table wp_posts totals 104.6 MB, over the --max-table-mb limit of 100 MB, so archive or prune old rows, or raise the limit if the size is expected
ERROR [oversized] wp_postmeta: table wp_postmeta totals 275.05 MB, over the --max-table-mb limit of 100 MB, so archive or prune old rows, or raise the limit if the size is expected
ERROR [oversized] wp_actionscheduler_actions: table wp_actionscheduler_actions totals 117.7 MB, over the --max-table-mb limit of 100 MB, so archive or prune old rows, or raise the limit if the size is expected
ERROR [oversized] wp_backup_posts: table wp_backup_posts totals 104.6 MB, over the --max-table-mb limit of 100 MB, so archive or prune old rows, or raise the limit if the size is expected
WARNING [overhead] wp_postmeta: table wp_postmeta has 12.8 MB of overhead, over the --max-overhead-mb limit of 10 MB, so run OPTIMIZE TABLE to reclaim it
WARNING [overhead] wp_actionscheduler_actions: table wp_actionscheduler_actions has 10.01 MB of overhead, over the --max-overhead-mb limit of 10 MB, so run OPTIMIZE TABLE to reclaim it
ERROR [myisam] wp_actionscheduler_logs: table wp_actionscheduler_logs uses the MyISAM engine, which has no crash recovery and locks the whole table on writes, so convert it to InnoDB with ALTER TABLE wp_actionscheduler_logs ENGINE=InnoDB
ERROR [orphaned] wp_gf_entry: table wp_gf_entry (prefix gf) matches no active plugin, so check whether its plugin was removed and drop the table if nothing needs it
ERROR [orphaned] wp_gf_entry_meta: table wp_gf_entry_meta (prefix gf) matches no active plugin, so check whether its plugin was removed and drop the table if nothing needs it
ERROR [orphaned] wp_old_plugin_data: table wp_old_plugin_data (prefix old) matches no active plugin, so check whether its plugin was removed and drop the table if nothing needs it
ERROR [orphaned] wp_empty_cache: table wp_empty_cache (prefix empty) matches no active plugin, so check whether its plugin was removed and drop the table if nothing needs it
ERROR [orphaned] wp_backup_posts: table wp_backup_posts (prefix backup) matches no active plugin, so check whether its plugin was removed and drop the table if nothing needs it
ERROR [empty-large] wp_old_plugin_data: table wp_old_plugin_data has 0 rows but totals 1.6 MB, so it holds leftover data or overhead, drop it or truncate it
WARNING [stale] wp_actionscheduler_actions: table wp_actionscheduler_actions was last optimized 2026-06-01, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [stale] wp_actionscheduler_logs: table wp_actionscheduler_logs was last optimized 2026-06-01, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [stale] wp_gf_entry: table wp_gf_entry was last optimized 2026-05-20, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [stale] wp_gf_entry_meta: table wp_gf_entry_meta was last optimized 2026-05-20, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [stale] wp_old_plugin_data: table wp_old_plugin_data was last optimized 2025-01-10, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [stale] wp_redirection_logs: table wp_redirection_logs was last optimized 2026-06-08, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
ERROR [missing-core] database: core table wp_links is missing from the export, so check whether the export is complete or the table was dropped
ERROR [duplicate-prefix] wp_backup_posts: table wp_backup_posts is a second copy of core table wp_posts under the wp_backup_ prefix, so check whether it is a leftover copy and drop it if nothing needs it
WARNING [collation-mismatch] wp_yoast_seo_links: table wp_yoast_seo_links uses collation utf8mb4_unicode_520_ci, not the site collation utf8mb4_unicode_ci, so convert it to avoid mixed-collation join errors

Tables: 24, findings: 28, errors: 19, warnings: 9
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 4, overhead: 2, MyISAM tables: 1, orphaned tables: 5, empty but large: 1, stale tables: 6, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 1, index-heavy tables: 0, bad data: 6

Largest tables:
table                            rows  data MB index MB total MB  over MB engine  collation          findings status
wp_postmeta                     96410   210.75    64.30   275.05    12.80 InnoDB  utf8mb4_unicode_ci        2   high
wp_actionscheduler_actions     128400    96.30    21.40   117.70    10.01 InnoDB  utf8mb4_unicode_ci        3   high
wp_backup_posts                 18420    96.40     8.20   104.60     0.40 InnoDB  utf8mb4_unicode_ci        3   high
wp_posts                        18420    96.40     8.20   104.60     0.40 InnoDB  utf8mb4_unicode_ci        1   high
wp_woocommerce_sessions         48210    88.20    11.80   100.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_actionscheduler_logs         96400    54.10    12.20    66.30     4.60 MyISAM  utf8mb4_unicode_ci        2   high
wp_woocommerce_order_items      31240    42.60     9.40    52.00    10.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_gf_entry_meta                96400    28.40     9.60    38.00     0.00 InnoDB  utf8mb4_unicode_ci        2   high
wp_yoast_indexable              22100    18.90     8.40    27.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_yoast_seo_links              18420    12.40     6.10    18.50     0.00 InnoDB  utf8mb4_unicode...        1 medium
wp_gf_entry                      8420     9.80     3.20    13.00     0.00 InnoDB  utf8mb4_unicode_ci        2   high
wp_term_relationships           28440     3.80     2.10     5.90     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_comments                      3210     4.10     1.20     5.30     0.10 InnoDB  utf8mb4_unicode_ci        0  clean
wp_usermeta                      9640     3.20     1.40     4.60     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_redirection_logs              9640     2.40     1.10     3.50     0.00 InnoDB  utf8mb4_unicode_ci        1 medium
wp_commentmeta                   8420     2.30     0.90     3.20     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_options                       3420     2.10     0.60     2.70     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_rank_math_analytics           1240     1.20     0.60     1.80     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_old_plugin_data                  0     1.20     0.40     1.60     0.00 InnoDB  utf8mb4_unicode_ci        3   high
wp_termmeta                      1204     0.60     0.40     1.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_term_taxonomy                  512     0.40     0.30     0.70     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_terms                          486     0.30     0.20     0.50     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_users                          128     0.20     0.10     0.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_empty_cache                      0     0.00     0.00     0.00     0.00 InnoDB  utf8mb4_unicode_ci        1   high
```

The sample file holds 30 data rows. Six are skipped
(row 26 is malformed, row 27 has no table name, row
28 has a row count of `many`, row 29 has a data size
of `huge`, row 30 has an overhead of `lots`, row 31
has a bad optimized date), so 24 tables are audited:
11 of the 12 core tables plus 13 plugin tables, with
649,180 rows and 948.15 MB between them. The headline
cases are wp_postmeta at 275.05 MB with 12.80 MB of
overhead; wp_actionscheduler_actions at 117.70 MB
with 10.01 MB of overhead and last optimized 188 days
before the audit; wp_actionscheduler_logs on MyISAM
and stale; wp_gf_entry and wp_gf_entry_meta orphaned
and stale, the Gravity Forms tables left behind after
the plugin was removed; wp_old_plugin_data with zero
rows but 1.60 MB; wp_backup_posts, a second copy of
wp_posts under a second prefix and orphaned; wp_links
missing from the export; and wp_yoast_seo_links on a
different collation. The boundary rows pass on
purpose: wp_woocommerce_sessions totals exactly
100.00 MB, wp_woocommerce_order_items has exactly
10.00 MB of overhead, wp_rank_math_analytics was
last optimized exactly 180 days before the audit
date, and wp_empty_cache has zero rows and 0 MB.
The boundary rows that fail on purpose are
wp_actionscheduler_actions with 10.01 MB of
overhead, wp_redirection_logs optimized 181 days
before the audit date, and wp_old_plugin_data with
zero rows and 1.60 MB.

## Example: clean run

`examples/clean.csv` holds the 12 core tables with
sensible sizes, no overhead, matching collations,
and recent optimization dates. It passes at the
default "now" on 2026-12-09 as well as with the
pinned date.

```bash
python3 wp_database_doctor.py examples/clean.csv --as-of 2026-12-06
```

```

Tables: 12, findings: 0, errors: 0, warnings: 0
Rows: 170290, total size: 172.40 MB (data 147.00 MB, index 25.40 MB, overhead 0.00 MB), core tables: 12 of 12, InnoDB: 12, MyISAM: 0
Oversized tables: 0, overhead: 0, MyISAM tables: 0, orphaned tables: 0, empty but large: 0, stale tables: 0, missing core tables: 0, duplicate prefixes: 0, collation mismatches: 0, index-heavy tables: 0, bad data: 0

Largest tables:
table                            rows  data MB index MB total MB  over MB engine  collation          findings status
wp_posts                        18420    80.00     8.20    88.20     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_postmeta                     96410    50.00    10.00    60.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_term_relationships           28440     3.80     2.10     5.90     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_comments                      3210     4.10     1.20     5.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_usermeta                      9640     3.20     1.40     4.60     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_commentmeta                   8420     2.30     0.90     3.20     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_options                       3420     2.10     0.60     2.70     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_termmeta                      1204     0.60     0.40     1.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_term_taxonomy                  512     0.40     0.30     0.70     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_terms                          486     0.30     0.20     0.50     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_users                          128     0.20     0.10     0.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_links                            0     0.00     0.00     0.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean

All tables clean.
```

## Example: warnings only

`examples/warnings-only.csv` holds the 12 core
tables with three warnings and nothing else: wp_posts
with 10.50 MB of overhead, wp_postmeta last optimized
219 days before the audit, and wp_options on the
utf8mb4_unicode_520_ci collation. That is 3 findings,
0 errors, 3 warnings. It passes `--check` and fails
`--check --strict`.

```bash
python3 wp_database_doctor.py examples/warnings-only.csv --as-of 2026-12-06 --check
```

```
WARNING [overhead] wp_posts: table wp_posts has 10.5 MB of overhead, over the --max-overhead-mb limit of 10 MB, so run OPTIMIZE TABLE to reclaim it
WARNING [stale] wp_postmeta: table wp_postmeta was last optimized 2026-05-01, more than 180 days ago, so run OPTIMIZE TABLE or ANALYZE TABLE
WARNING [collation-mismatch] wp_options: table wp_options uses collation utf8mb4_unicode_520_ci, not the site collation utf8mb4_unicode_ci, so convert it to avoid mixed-collation join errors

Tables: 12, findings: 3, errors: 0, warnings: 3
Rows: 170290, total size: 172.40 MB (data 147.00 MB, index 25.40 MB, overhead 10.50 MB), core tables: 12 of 12, InnoDB: 12, MyISAM: 0
Oversized tables: 0, overhead: 1, MyISAM tables: 0, orphaned tables: 0, empty but large: 0, stale tables: 1, missing core tables: 0, duplicate prefixes: 0, collation mismatches: 1, index-heavy tables: 0, bad data: 0

Largest tables:
table                            rows  data MB index MB total MB  over MB engine  collation          findings status
wp_posts                        18420    80.00     8.20    88.20    10.50 InnoDB  utf8mb4_unicode_ci        1 medium
wp_postmeta                     96410    50.00    10.00    60.00     0.00 InnoDB  utf8mb4_unicode_ci        1 medium
wp_term_relationships           28440     3.80     2.10     5.90     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_comments                      3210     4.10     1.20     5.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_usermeta                      9640     3.20     1.40     4.60     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_commentmeta                   8420     2.30     0.90     3.20     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_options                       3420     2.10     0.60     2.70     0.00 InnoDB  utf8mb4_unicode...        1 medium
wp_termmeta                      1204     0.60     0.40     1.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_term_taxonomy                  512     0.40     0.30     0.70     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_terms                          486     0.30     0.20     0.50     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_users                          128     0.20     0.10     0.30     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
wp_links                            0     0.00     0.00     0.00     0.00 InnoDB  utf8mb4_unicode_ci        0  clean
```

Exit code 0 with `--check`, exit code 1 with
`--check --strict`.

## Example: flag variations

Lowering the size cap to 50 MB flags three more
tables as oversized: wp_woocommerce_sessions at
exactly 100.00 MB, wp_actionscheduler_logs at
66.30 MB, and wp_woocommerce_order_items at
52.00 MB:

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --active-plugins examples/active-plugins.txt --max-table-mb 50
```

```
Tables: 24, findings: 31, errors: 22, warnings: 9
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 7, overhead: 2, MyISAM tables: 1, orphaned tables: 5, empty but large: 1, stale tables: 6, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 1, index-heavy tables: 0, bad data: 6
```

Lowering the overhead cap to 5 MB flags
wp_woocommerce_order_items as well, since it has
exactly 10.00 MB of overhead:

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --active-plugins examples/active-plugins.txt --max-overhead-mb 5
```

```
Tables: 24, findings: 29, errors: 19, warnings: 10
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 4, overhead: 3, MyISAM tables: 1, orphaned tables: 5, empty but large: 1, stale tables: 6, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 1, index-heavy tables: 0, bad data: 6
```

Shortening the stale window to 30 days flags
wp_rank_math_analytics as well, since it was last
optimized exactly 180 days before the audit:

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --active-plugins examples/active-plugins.txt --stale-days 30
```

```
Tables: 24, findings: 29, errors: 19, warnings: 10
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 4, overhead: 2, MyISAM tables: 1, orphaned tables: 5, empty but large: 1, stale tables: 7, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 1, index-heavy tables: 0, bad data: 6
```

Changing the site collation to utf8mb4_unicode_520_ci
flags every other table, since only
wp_yoast_seo_links uses that collation:

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06 \
  --active-plugins examples/active-plugins.txt --site-collation utf8mb4_unicode_520_ci
```

```
Tables: 24, findings: 50, errors: 19, warnings: 31
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 4, overhead: 2, MyISAM tables: 1, orphaned tables: 5, empty but large: 1, stale tables: 6, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 23, index-heavy tables: 0, bad data: 6
```

Running without `--active-plugins` skips the orphan
check instead of failing it, so the five orphaned
tables drop out:

```bash
python3 wp_database_doctor.py examples/sample.csv --as-of 2026-12-06
```

```
Tables: 24, findings: 23, errors: 14, warnings: 9
Rows: 649180, total size: 948.15 MB (data 776.05 MB, index 172.10 MB, overhead 38.31 MB), core tables: 11 of 12, InnoDB: 23, MyISAM: 1
Oversized tables: 4, overhead: 2, MyISAM tables: 1, orphaned tables: 0, empty but large: 1, stale tables: 6, missing core tables: 1, duplicate prefixes: 1, collation mismatches: 1, index-heavy tables: 0, bad data: 6
```

## Flags

```bash
python3 wp_database_doctor.py tables.csv [options]
cat tables.csv | python3 wp_database_doctor.py
```

| Flag | Default | Meaning |
| ---- | ------- | ------- |
| `csv_file` | stdin | CSV file to audit, or `-` to read stdin |
| `--max-table-mb` | 100 | Total size in MB above which a table counts as oversized |
| `--max-overhead-mb` | 10 | Overhead in MB above which a table counts as having too much overhead |
| `--stale-days` | 180 | Days since the last optimization after which a table counts as stale |
| `--active-plugins` | none | File listing the active plugins, one per line, used for the orphaned tables check |
| `--prefix` | auto-detected | Site table prefix, for example `wp_` or `mysite_`, used as-is including its trailing underscore instead of auto-detection from the core tables |
| `--site-collation` | utf8mb4_unicode_ci | Site collation every table is compared against |
| `--as-of` | now | Audit reference time; a date-only value means midnight UTC at the start of that day |
| `--json` | off | Emit JSON instead of text, with the same summary counts, a findings list, and the largest-tables table |
| `--check` | off | Exit 1 when any error is found |
| `--strict` | off | With `--check`, also exit 1 on warnings |
| `--out` | none | Write the report to a file instead of stdout |

Exit codes: 0 means the audit ran and, with `--check`,
no error was found; 1 means `--check` found an error
(or a warning with `--strict`); 2 means the input, the
`--as-of` date, a flag value, or the `--active-plugins`
file could not be read.

## Judgment calls

* Total size is data size plus index size.
  Overhead is not part of the total, since overhead
  is space already allocated but unused. The
  oversized check compares the total against
  --max-table-mb (default 100), so a table totalling
  exactly 100 MB passes and 100.01 fails.
* The overhead check compares the overhead column
  against --max-overhead-mb (default 10), so exactly
  10 MB passes and 10.01 warns.
* An index-heavy table is a warning when its index
  size is larger than its data size, so a table that
  costs more to index than to store is easy to spot
  and check for redundant indexes. Equal data and
  index sizes pass, and a table with no index size
  recorded is skipped.
* A MyISAM table is an error: MyISAM has no crash
  recovery and locks the whole table on writes. Any
  other non-blank engine value is accepted without a
  finding, and a blank engine skips the check.
* An orphaned table is a non-core table whose name
  prefix and whose plugin owner both match no entry
  in the --active-plugins file. The check is skipped,
  not failed, when no --active-plugins file is given.
  The site prefix is auto-detected as the most common
  prefix of the core tables in the export, default
  wp_, unless `--prefix` is given, in which case that
  value is used as-is (including its trailing
  underscore) instead of auto-detection everywhere
  the prefix is used, and a table's plugin prefix is the first
  segment after the site prefix, so
  wp_woocommerce_sessions has prefix woocommerce.
  Matching is normalized (lowercased, separators
  removed): a value matches an entry when they are
  equal, when the entry starts with the value, when
  the value starts with the entry, or when the value
  equals one token of the entry, so prefix rank
  matches entry rank-math and owner Yoast SEO
  matches entry yoast-seo. One built-in alias exists:
  prefix wc matches entry woocommerce, since
  WooCommerce creates both wp_woocommerce_* and
  wp_wc_* tables and wc is not a string prefix of
  woocommerce. Any other short prefix must be listed
  under its own name in the active plugins file. A
  table whose plugin owner is WordPress core is never
  orphaned. A missing or unreadable --active-plugins
  file is an error, exit code 2.
* An empty-but-large table is a table with zero rows
  and a total size above a fixed 1 MB, so zero rows
  and exactly 1 MB passes and 1.01 fails, and zero
  rows with 0 MB passes. The threshold is fixed in
  this version; a --empty-large-mb flag is a seeded
  good first issue.
* A stale table is a table whose last optimized date
  is more than --stale-days (default 180) days before
  --as-of, so a table optimized exactly 180 days
  before --as-of passes and one optimized 181 days
  before warns. A table with no optimized date
  recorded is never flagged here, and a table
  optimized after --as-of is not stale.
* A core table is present when its name equals the
  site prefix plus its suffix, so a site on a custom
  prefix still passes the missing-core check:
  mysite_posts counts as wp_posts. A table that
  merely ends in a core suffix does not count:
  wp_yoast_seo_links is not wp_links and
  wp_backup_posts is not wp_posts. One error is
  reported per missing core table, attributed to the
  database rather than to any one table, and named by
  its canonical wp_ name. The check assumes a full
  tables export; a partial export reports the tables
  it does not contain.
* A duplicate prefix is two tables with the same core
  suffix under different prefixes, for example
  wp_posts and wp_backup_posts, which usually means a
  leftover copy from a prefix change or a second
  install in the same database. One error is reported
  per extra table, naming the table it duplicates and
  the second prefix. Multisite blog tables such as
  wp_2_posts are excluded, since they share the site
  prefix plus a blog id and are meant to be there.
* A collation mismatch is a warning when a table's
  collation differs from --site-collation (default
  utf8mb4_unicode_ci), compared case-insensitively.
  A blank collation skips the check.
* Rows with the wrong number of fields, no table
  name, a row count that is not a whole number, a
  data, index, or overhead size that is not a number,
  a negative row count or size, or an unreadable last
  optimized date are reported as bad-data errors and
  skipped, one finding each, so one bad row never
  crashes the run. A row with a blank row count or
  size is a bad-data error.
* Only the table column is required. The other
  columns are optional, and the checks that need a
  missing column are skipped.
* --as-of is the audit reference time. A date-only
  value means midnight UTC at the start of that day,
  so use the day after your last export date, for
  example --as-of 2026-12-06 for an export ending
  2026-12-05.
* Dates are parsed defensively: ISO 8601 with or
  without a timezone, plus common day/month/year
  forms. A naive date is read as UTC.
* Findings attach to one table: oversized, overhead,
  index-heavy, myisam, orphaned, empty-large, stale,
  duplicate-prefix, and collation-mismatch attach to
  the table name; missing-core findings attach to the
  database and appear in no table row; bad-data
  findings attach to the row number and appear in no
  table row. Two tables sharing one name keep
  separate table rows, each with its own findings.

## Tests

109 tests, covering every check, the boundary cases
(a table totalling exactly 100 MB passes and 100.01
fails, overhead of exactly 10 MB passes and 10.01
warns, a table whose index size equals its data
size passes the index-heavy check and one whose
index is larger warns, a table last optimized
exactly 180 days before the audit date passes
and 181 warns, a table whose
prefix matches an active plugin passes the orphan
check, a missing wp_posts fails as a missing core
table, without --active-plugins the orphan check is
skipped not failed, a table with zero rows and 0 MB
passes the empty-but-large check, zero rows and
exactly 1 MB passes and 1.01 fails, a duplicate
prefix is flagged while a multisite wp_2_posts table
is not, a custom prefix still satisfies the
missing-core check, --prefix wp_ on the sample file
gives identical counts to the default run, a mysite_
CSV with --prefix wp_ reports 12 missing-core errors,
and wp_yoast_seo_links does not
count as wp_links), malformed rows, the sample files
with their exact counts, the flag variations with
their exact counts, the JSON output mirroring the
text output, and the CLI exit codes.

```bash
python3 -m unittest discover -s tests
```
