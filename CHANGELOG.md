# Changelog

## Unreleased

* Added the `index-heavy` warning: a table whose
  index size is larger than its data size is
  flagged, naming both sizes, so a table that
  costs more to index than to store is easy to
  spot and check for redundant indexes. Equal
  data and index sizes pass, and a table with
  no index size recorded is skipped.
* Add a `--prefix` flag taking the site table
  prefix explicitly, for example `wp_` or
  `mysite_`, used as-is including its trailing
  underscore instead of auto-detection from the
  core tables. When given it replaces
  auto-detection everywhere the prefix is used:
  the core table check, the orphan check, and
  the duplicate prefix check.

## 1.0.0 - 2026-12-09

Initial release.

* WordPress database tables audit over a tables
  CSV export: tables over --max-table-mb
  (default 100), tables with overhead above
  --max-overhead-mb (default 10), MyISAM tables,
  orphaned tables whose name prefix matches no
  active plugin (via an optional
  --active-plugins file), tables with zero rows
  but size above a 1 MB cap, tables not
  optimized in --stale-days (default 180) days,
  missing core tables from the WordPress
  12-table default set (wp_posts, wp_postmeta,
  wp_comments, wp_commentmeta, wp_terms,
  wp_term_taxonomy, wp_term_relationships,
  wp_termmeta, wp_users, wp_usermeta, wp_options,
  wp_links), duplicate table prefixes, tables
  whose collation differs from --site-collation
  (default utf8mb4_unicode_ci), plus bad data.
* Largest-tables table (one row per table,
  ranked by total size largest first, with a
  high, medium, or clean status label) showing
  row counts, data, index, total, and overhead
  sizes, engine, and collation, plus totals for
  rows, data, index, overhead, and total size,
  core tables present, and InnoDB and MyISAM
  counts, plus per-rule counts.
* Thresholds are strict: a table totalling
  exactly --max-table-mb passes and 0.01 MB over
  fails, overhead of exactly --max-overhead-mb
  passes and 0.01 MB over warns, a table
  optimized exactly --stale-days before --as-of
  passes and one day earlier warns, a table
  with zero rows and exactly 1 MB passes and
  1.01 MB fails.
* Judgment calls: total size is data size plus
  index size, overhead is not part of the total;
  a core table is present when its name equals
  the site prefix plus its suffix, so a custom
  prefix still passes while a table that merely
  ends in a core suffix (wp_yoast_seo_links,
  wp_backup_posts) does not count; the site
  prefix is auto-detected as the most common
  prefix of the core tables, default wp_; a
  duplicate prefix is two tables with the same
  core suffix under different prefixes, with
  multisite blog tables such as wp_2_posts
  excluded; orphan matching is normalized
  (lowercased, separators removed) on the table
  prefix and the plugin owner column, with one
  built-in alias (wc matches woocommerce),
  tables owned by WordPress core are never
  orphaned, and without --active-plugins the
  check is skipped, not failed; collation is
  compared case-insensitively and a blank
  collation skips the check; a blank optimized
  date skips the stale check; --as-of is the
  audit reference time and a date-only value
  means midnight UTC at the start of that day.
* Data quality checks: malformed rows, missing
  table names, row counts that are not whole
  numbers, data, index, or overhead sizes that
  are not numbers, negative row counts or sizes,
  and unreadable last optimized dates. A bad row
  is reported and skipped, one finding each, so
  one bad row never crashes the run.
* Text and --json output, --out file output,
  --as-of, --max-table-mb, --max-overhead-mb,
  --stale-days, --active-plugins, and
  --site-collation flags, CSV input from a file
  argument or stdin, and a --check CI gate that
  exits 1 on errors (and on warnings with
  --strict).
* Zero dependencies, Python 3.9 or newer.
