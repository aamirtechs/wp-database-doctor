"""Tests for wp_database_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wp_database_doctor as wdd

AS_OF = "2026-12-06"
HEADER = ("table,rows,data_mb,index_mb,overhead_mb,engine,"
          "collation,last_optimized,plugin_owner\n")
EXAMPLES = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples")
ACTIVE_PLUGINS = os.path.join(EXAMPLES, "active-plugins.txt")

CORE_NAMES = (
    "wp_posts", "wp_postmeta", "wp_comments", "wp_commentmeta",
    "wp_terms", "wp_term_taxonomy", "wp_term_relationships",
    "wp_termmeta", "wp_users", "wp_usermeta", "wp_options",
    "wp_links")


def table_row(name, rows=100, data="1.00", index="0.50",
              overhead="0.00", engine="InnoDB",
              collation="utf8mb4_unicode_ci",
              optimized="2026-11-20", owner=""):
    """Build one CSV data row."""
    return "%s,%s,%s,%s,%s,%s,%s,%s,%s\n" % (
        name, rows, data, index, overhead, engine, collation,
        optimized, owner)


def core_csv():
    """Build a CSV with the 12 clean core tables."""
    text = HEADER
    for name in CORE_NAMES:
        text += table_row(name, owner="WordPress core")
    return text


def audit_text(text, as_of=AS_OF, **kwargs):
    """Parse and audit CSV text, return tables, findings, summary."""
    tables, findings = wdd.parse_csv(io.StringIO(text))
    audit_findings = wdd.audit(
        tables, wdd.parse_date(as_of), **kwargs)
    findings.extend(audit_findings)
    summary_kwargs = {
        key: kwargs[key] for key in ("site_prefix", "prefix")
        if key in kwargs}
    summary = wdd.summarize(tables, findings, **summary_kwargs)
    return tables, findings, summary


def findings_by_rule(findings, rule):
    """Return the findings for one rule."""
    return [item for item in findings if item.rule == rule]


def run_cli(argv, stdin_text=None):
    """Run main with argv, return (exit code, stdout, stderr)."""
    old_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
    out = io.StringIO()
    err = io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = wdd.main(argv)
    except SystemExit as exc:
        code = exc.code
    finally:
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


def run_sample_file(*args):
    """Run the CLI on the sample file, return (code, out, err)."""
    argv = [os.path.join(EXAMPLES, "sample.csv"), "--as-of", AS_OF,
            "--active-plugins", ACTIVE_PLUGINS]
    argv.extend(args)
    return run_cli(argv)


class TestOversized(unittest.TestCase):
    """The oversized check and its boundary."""

    def test_total_exactly_100_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="90.00", index="10.00"))
        self.assertEqual(findings_by_rule(findings, "oversized"), [])

    def test_total_100_01_fails(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="90.00", index="10.01"))
        flagged = findings_by_rule(findings, "oversized")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "wp_big")
        self.assertEqual(flagged[0].severity, "error")

    def test_data_alone_over_cap_fails(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="101.00", index="0.00"))
        self.assertEqual(
            len(findings_by_rule(findings, "oversized")), 1)

    def test_overhead_not_part_of_total(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="90.00", index="10.00",
                overhead="50.00"))
        self.assertEqual(findings_by_rule(findings, "oversized"), [])
        self.assertEqual(
            len(findings_by_rule(findings, "overhead")), 1)

    def test_max_table_mb_flag(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="40.00", index="10.00"),
            max_table_mb=50.0)
        self.assertEqual(
            len(findings_by_rule(findings, "oversized")), 0)
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="40.00", index="10.01"),
            max_table_mb=50.0)
        self.assertEqual(
            len(findings_by_rule(findings, "oversized")), 1)


class TestOverhead(unittest.TestCase):
    """The overhead check and its boundary."""

    def test_overhead_exactly_10_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", overhead="10.00"))
        self.assertEqual(findings_by_rule(findings, "overhead"), [])

    def test_overhead_10_01_warns(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", overhead="10.01"))
        flagged = findings_by_rule(findings, "overhead")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "warning")

    def test_max_overhead_mb_flag(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", overhead="6.00"),
            max_overhead_mb=5.0)
        self.assertEqual(
            len(findings_by_rule(findings, "overhead")), 1)


class TestIndexHeavy(unittest.TestCase):
    """The index-heavy check and its boundary."""

    def test_index_larger_than_data_warns_naming_both_sizes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="1.00", index="2.00"))
        flagged = findings_by_rule(findings, "index-heavy")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "wp_big")
        self.assertEqual(flagged[0].severity, "warning")
        self.assertIn("1.00", flagged[0].message)
        self.assertIn("2.00", flagged[0].message)
        self.assertEqual(summary["index_heavy"], 1)

    def test_equal_data_and_index_sizes_pass(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", rows=10, data="2.00", index="2.00"))
        self.assertEqual(findings_by_rule(findings, "index-heavy"), [])
        self.assertEqual(summary["index_heavy"], 0)

    def test_missing_index_size_skips_check(self):
        text = "table,rows,data_mb\nwp_big,100,1.00\n"
        tables, findings, summary = audit_text(text)
        self.assertEqual(findings_by_rule(findings, "index-heavy"), [])


class TestMyISAM(unittest.TestCase):
    """The MyISAM check."""

    def test_myisam_errors(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", engine="MyISAM"))
        flagged = findings_by_rule(findings, "myisam")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "error")

    def test_myisam_lowercase_errors(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", engine="myisam"))
        self.assertEqual(
            len(findings_by_rule(findings, "myisam")), 1)

    def test_innodb_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", engine="InnoDB"))
        self.assertEqual(findings_by_rule(findings, "myisam"), [])

    def test_other_engine_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", engine="MEMORY"))
        self.assertEqual(findings_by_rule(findings, "myisam"), [])

    def test_blank_engine_skips_check(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", engine=""))
        self.assertEqual(findings_by_rule(findings, "myisam"), [])


class TestOrphaned(unittest.TestCase):
    """The orphaned tables check."""

    def test_prefix_matching_active_plugin_passes(self):
        plugins = ["woocommerce"]
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_woocommerce_sessions", owner="WooCommerce"),
            active_plugins=plugins)
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])

    def test_short_prefix_matches_by_start(self):
        plugins = ["woocommerce"]
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_wc_orders", owner=""),
            active_plugins=plugins)
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])

    def test_owner_matching_active_plugin_passes(self):
        plugins = ["yoast-seo"]
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_yoast_seo_links", owner="Yoast SEO"),
            active_plugins=plugins)
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])

    def test_no_match_fails(self):
        plugins = ["woocommerce"]
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_gf_entry", owner="Gravity Forms"),
            active_plugins=plugins)
        flagged = findings_by_rule(findings, "orphaned")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "wp_gf_entry")
        self.assertEqual(flagged[0].severity, "error")
        self.assertIn("gf", flagged[0].message)

    def test_without_active_plugins_skipped_not_failed(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_gf_entry", owner="Gravity Forms"))
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])
        self.assertEqual(summary["findings"], 0)

    def test_core_tables_never_orphaned(self):
        plugins = ["woocommerce"]
        tables, findings, summary = audit_text(
            core_csv(), active_plugins=plugins)
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])

    def test_wordpress_core_owner_never_orphaned(self):
        plugins = ["woocommerce"]
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_blog_versions", owner="WordPress core"),
            active_plugins=plugins)
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])

    def test_active_plugins_file_loading(self):
        plugins = wdd.load_active_plugins(ACTIVE_PLUGINS)
        self.assertEqual(plugins, [
            "woocommerce", "action-scheduler", "yoast-seo",
            "rank-math", "redirection"])

    def test_missing_active_plugins_file_errors(self):
        with self.assertRaises(ValueError):
            wdd.load_active_plugins("/no/such/plugins.txt")


class TestEmptyLarge(unittest.TestCase):
    """The zero rows but size above a cap check."""

    def test_zero_rows_zero_mb_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_empty", rows=0, data="0.00", index="0.00"))
        self.assertEqual(
            findings_by_rule(findings, "empty-large"), [])

    def test_zero_rows_exactly_1_mb_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_empty", rows=0, data="0.60", index="0.40"))
        self.assertEqual(
            findings_by_rule(findings, "empty-large"), [])

    def test_zero_rows_1_01_mb_fails(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_empty", rows=0, data="0.61", index="0.40"))
        flagged = findings_by_rule(findings, "empty-large")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "error")

    def test_rows_present_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_empty", rows=1, data="50.00", index="10.00"))
        self.assertEqual(
            findings_by_rule(findings, "empty-large"), [])


class TestStale(unittest.TestCase):
    """The stale tables check and its boundary."""

    def test_exactly_180_days_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", optimized="2026-06-09"))
        self.assertEqual(findings_by_rule(findings, "stale"), [])

    def test_181_days_warns(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", optimized="2026-06-08"))
        flagged = findings_by_rule(findings, "stale")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "warning")

    def test_blank_date_skips_check(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", optimized=""))
        self.assertEqual(findings_by_rule(findings, "stale"), [])

    def test_future_date_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", optimized="2026-12-20"))
        self.assertEqual(findings_by_rule(findings, "stale"), [])

    def test_stale_days_flag(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", optimized="2026-06-09"),
            stale_days=30)
        self.assertEqual(
            len(findings_by_rule(findings, "stale")), 1)


class TestMissingCore(unittest.TestCase):
    """The missing core tables check."""

    def test_missing_wp_posts_fails(self):
        text = HEADER
        for name in CORE_NAMES:
            if name == "wp_posts":
                continue
            text += table_row(name, owner="WordPress core")
        tables, findings, summary = audit_text(text)
        flagged = findings_by_rule(findings, "missing-core")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "database")
        self.assertEqual(flagged[0].severity, "error")
        self.assertIn("wp_posts", flagged[0].message)

    def test_all_core_present_passes(self):
        tables, findings, summary = audit_text(core_csv())
        self.assertEqual(
            findings_by_rule(findings, "missing-core"), [])
        self.assertEqual(summary["core_tables_present"], 12)

    def test_custom_prefix_counts_as_core(self):
        text = HEADER
        for name in CORE_NAMES:
            custom = "mysite_" + name[3:]
            text += table_row(custom, owner="WordPress core")
        tables, findings, summary = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "missing-core"), [])
        self.assertEqual(summary["core_tables_present"], 12)

    def test_yoast_links_does_not_count_as_wp_links(self):
        text = HEADER
        for name in CORE_NAMES:
            if name == "wp_links":
                continue
            text += table_row(name, owner="WordPress core")
        text += table_row("wp_yoast_seo_links", owner="Yoast SEO")
        tables, findings, summary = audit_text(text)
        flagged = findings_by_rule(findings, "missing-core")
        self.assertEqual(len(flagged), 1)
        self.assertIn("wp_links", flagged[0].message)

    def test_empty_export_reports_all_12_missing(self):
        tables, findings, summary = audit_text(HEADER)
        self.assertEqual(
            len(findings_by_rule(findings, "missing-core")), 12)
        self.assertEqual(summary["core_tables_present"], 0)


class TestDuplicatePrefix(unittest.TestCase):
    """The duplicate table prefixes check."""

    def test_backup_copy_flagged(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_backup_posts"))
        flagged = findings_by_rule(findings, "duplicate-prefix")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "wp_backup_posts")
        self.assertEqual(flagged[0].severity, "error")
        self.assertIn("wp_posts", flagged[0].message)
        self.assertIn("wp_backup_", flagged[0].message)

    def test_multisite_blog_table_not_flagged(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_2_posts"))
        self.assertEqual(
            findings_by_rule(findings, "duplicate-prefix"), [])

    def test_single_prefix_passes(self):
        tables, findings, summary = audit_text(core_csv())
        self.assertEqual(
            findings_by_rule(findings, "duplicate-prefix"), [])

    def test_non_core_table_with_same_suffix_word_passes(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_my_posts_archive"))
        self.assertEqual(
            findings_by_rule(findings, "duplicate-prefix"), [])


class TestPrefixFlag(unittest.TestCase):
    """The --prefix flag pinning the site table prefix."""

    def test_sample_with_prefix_wp_matches_default(self):
        code, out, err = run_sample_file()
        self.assertEqual(code, 0)
        code_prefix, out_prefix, err = run_sample_file(
            "--prefix", "wp_")
        self.assertEqual(code_prefix, 0)
        self.assertEqual(out_prefix, out)

    def test_missing_core_message_uses_effective_prefix(self):
        text = HEADER + table_row("mysite_options")
        for options, prefix in [({}, "mysite_"), ({"prefix": "other_"}, "other_")]:
            with self.subTest(prefix=prefix):
                _, findings, _ = audit_text(text, **options)
                missing = findings_by_rule(findings, "missing-core")
                self.assertTrue(any(
                    "core table %sposts is missing" % prefix in item.message
                    for item in missing))

    def test_mysite_core_with_prefix_wp_reports_12_missing_core(self):
        text = HEADER
        for name in CORE_NAMES:
            custom = "mysite_" + name[3:]
            text += table_row(custom, owner="WordPress core")
        tables, findings, summary = audit_text(
            text, prefix="wp_")
        flagged = findings_by_rule(findings, "missing-core")
        self.assertEqual(len(flagged), 12)
        self.assertEqual(summary["missing_core"], 12)
        self.assertEqual(summary["core_tables_present"], 0)
        tables, findings, summary = audit_text(text)
        self.assertEqual(
            findings_by_rule(findings, "missing-core"), [])
        self.assertEqual(summary["core_tables_present"], 12)

    def test_mysite_core_with_prefix_wp_cli_reports_12(self):
        text = HEADER
        for name in CORE_NAMES:
            custom = "mysite_" + name[3:]
            text += table_row(custom, owner="WordPress core")
        code, out, err = run_cli(
            ["-", "--as-of", AS_OF, "--prefix", "wp_"],
            stdin_text=text)
        self.assertEqual(code, 0)
        self.assertEqual(out.count("[missing-core]"), 12)
        self.assertIn("missing core tables: 12", out)
        self.assertIn("core tables: 0 of 12", out)
        code, out, err = run_cli(
            ["-", "--as-of", AS_OF], stdin_text=text)
        self.assertEqual(code, 0)
        self.assertIn("missing core tables: 0", out)

    def test_prefix_controls_orphan_and_duplicate_checks(self):
        text = HEADER
        for name in CORE_NAMES:
            custom = "mysite_" + name[3:]
            text += table_row(custom, owner="WordPress core")
        text += table_row("mysite_woocommerce_sessions")
        tables, findings, summary = audit_text(
            text, active_plugins=["woocommerce"],
            prefix="mysite_")
        self.assertEqual(findings_by_rule(findings, "orphaned"), [])
        tables, findings, summary = audit_text(
            text, active_plugins=["woocommerce"],
            prefix="wp_")
        self.assertEqual(
            len(findings_by_rule(findings, "orphaned")), 1)
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_2_posts"), prefix="wp_")
        self.assertEqual(
            findings_by_rule(findings, "duplicate-prefix"), [])
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_2_posts"), prefix="mysite_")
        self.assertEqual(
            len(findings_by_rule(findings, "duplicate-prefix")), 1)


class TestCollation(unittest.TestCase):
    """The collation mismatch check."""

    def test_matching_collation_passes(self):
        tables, findings, summary = audit_text(core_csv())
        self.assertEqual(
            findings_by_rule(findings, "collation-mismatch"), [])

    def test_different_collation_warns(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", collation="utf8mb4_unicode_520_ci"))
        flagged = findings_by_rule(
            findings, "collation-mismatch")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "warning")

    def test_collation_case_insensitive(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row(
                "wp_big", collation="UTF8MB4_UNICODE_CI"))
        self.assertEqual(
            findings_by_rule(findings, "collation-mismatch"), [])

    def test_blank_collation_skips_check(self):
        tables, findings, summary = audit_text(
            core_csv() + table_row("wp_big", collation=""))
        self.assertEqual(
            findings_by_rule(findings, "collation-mismatch"), [])

    def test_site_collation_flag(self):
        text = HEADER
        for name in CORE_NAMES:
            text += table_row(
                name, collation="utf8mb4_unicode_520_ci",
                owner="WordPress core")
        text += table_row(
            "wp_big", collation="utf8mb4_unicode_520_ci")
        tables, findings, summary = audit_text(
            text, site_collation="utf8mb4_unicode_520_ci")
        self.assertEqual(
            findings_by_rule(findings, "collation-mismatch"), [])
        tables, findings, summary = audit_text(
            core_csv(),
            site_collation="utf8mb4_unicode_520_ci")
        self.assertEqual(
            len(findings_by_rule(
                findings, "collation-mismatch")), 12)


class TestBadData(unittest.TestCase):
    """Bad data rows are reported and skipped."""

    def test_malformed_row(self):
        tables, findings, summary = audit_text(
            HEADER + "only_three,fields,here\n")
        flagged = findings_by_rule(findings, "malformed-row")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].subject, "row 2")
        self.assertEqual(len(tables), 0)

    def test_missing_table_name(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("", rows=1))
        flagged = findings_by_rule(findings, "missing-table")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(len(tables), 0)

    def test_invalid_rows(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", rows="many"))
        flagged = findings_by_rule(findings, "invalid-rows")
        self.assertEqual(len(flagged), 1)
        self.assertEqual(len(tables), 0)

    def test_negative_rows(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", rows="-5"))
        self.assertEqual(
            len(findings_by_rule(findings, "invalid-rows")), 1)

    def test_blank_rows(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", rows=""))
        self.assertEqual(
            len(findings_by_rule(findings, "invalid-rows")), 1)

    def test_invalid_data_size(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", data="huge"))
        flagged = findings_by_rule(findings, "invalid-data-size")
        self.assertEqual(len(flagged), 1)

    def test_invalid_index_size(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", index="huge"))
        flagged = findings_by_rule(
            findings, "invalid-index-size")
        self.assertEqual(len(flagged), 1)

    def test_invalid_overhead(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", overhead="lots"))
        flagged = findings_by_rule(findings, "invalid-overhead")
        self.assertEqual(len(flagged), 1)

    def test_negative_size(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", data="-1.00"))
        self.assertEqual(
            len(findings_by_rule(findings, "invalid-data-size")),
            1)

    def test_blank_size(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", data=""))
        self.assertEqual(
            len(findings_by_rule(findings, "invalid-data-size")),
            1)

    def test_invalid_optimized_date(self):
        tables, findings, summary = audit_text(
            HEADER + table_row("wp_big", optimized="not-a-date"))
        flagged = findings_by_rule(
            findings, "invalid-optimized-date")
        self.assertEqual(len(flagged), 1)

    def test_blank_lines_skipped(self):
        tables, findings, summary = audit_text(
            HEADER + "\n" + table_row("wp_posts"))
        self.assertEqual(len(tables), 1)
        self.assertEqual(summary["findings"], 11)

    def test_one_bad_row_never_crashes_run(self):
        tables, findings, summary = audit_text(
            HEADER + "bad,row\n" + table_row("wp_posts"))
        self.assertEqual(len(tables), 1)


class TestParsing(unittest.TestCase):
    """CSV parsing conventions."""

    def test_bom_header_handled(self):
        tables, findings, summary = audit_text(
            "\ufeff" + HEADER + table_row("wp_posts"))
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["name"], "wp_posts")

    def test_extra_columns_ignored(self):
        header = ("table,rows,data_mb,index_mb,overhead_mb,engine,"
                  "collation,last_optimized,plugin_owner,extra\n")
        row = table_row("wp_posts").rstrip("\n") + ",ignored\n"
        tables, findings, summary = audit_text(header + row)
        self.assertEqual(len(tables), 1)
        self.assertEqual(summary["findings"], 11)

    def test_alternate_header_names(self):
        header = ("table_name,row_count,data_size_mb,index_size_mb,"
                  "overhead_mb,engine,collation,last_optimized,"
                  "plugin_owner\n")
        tables, findings, summary = audit_text(
            header + table_row("wp_posts"))
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["rows"], 100)

    def test_missing_table_column_raises(self):
        with self.assertRaises(ValueError):
            wdd.parse_csv(io.StringIO(
                "rows,data_mb\n100,1.00\n"))

    def test_empty_input_raises(self):
        with self.assertRaises(ValueError):
            wdd.parse_csv(io.StringIO(""))

    def test_optional_columns_missing_skips_checks(self):
        text = "table\nwp_posts\nwp_postmeta\n"
        tables, findings, summary = audit_text(text)
        self.assertEqual(len(tables), 2)
        self.assertEqual(
            len(findings_by_rule(findings, "oversized")), 0)
        self.assertEqual(
            len(findings_by_rule(findings, "stale")), 0)
        self.assertEqual(
            len(findings_by_rule(findings, "missing-core")), 10)

    def test_site_prefix_detection(self):
        text = HEADER
        for name in CORE_NAMES:
            custom = "mysite_" + name[3:]
            text += table_row(custom, owner="WordPress core")
        tables, findings, summary = audit_text(text)
        self.assertEqual(
            wdd.detect_site_prefix(tables), "mysite_")

    def test_site_prefix_default_without_core_tables(self):
        tables, findings, summary = audit_text(HEADER)
        self.assertEqual(
            wdd.detect_site_prefix(tables), "wp_")

    def test_plugin_prefix_derivation(self):
        self.assertEqual(
            wdd.plugin_prefix_of(
                "wp_woocommerce_sessions", "wp_"),
            "woocommerce")
        self.assertEqual(
            wdd.plugin_prefix_of("wp_backup_posts", "wp_"),
            "backup")
        self.assertEqual(
            wdd.plugin_prefix_of("custom_table", "wp_"),
            "custom")


class TestMatching(unittest.TestCase):
    """Active plugin matching rules."""

    def test_exact_match(self):
        self.assertTrue(
            wdd.matches_plugin("woocommerce", "woocommerce"))

    def test_entry_starts_with_prefix(self):
        self.assertTrue(
            wdd.matches_plugin("wc", "woocommerce"))
        self.assertTrue(
            wdd.matches_plugin("rank", "rank-math"))

    def test_prefix_starts_with_entry(self):
        self.assertTrue(
            wdd.matches_plugin("woocommerce", "woo"))

    def test_token_match(self):
        self.assertTrue(
            wdd.matches_plugin("seo", "wordpress-seo"))

    def test_owner_match(self):
        self.assertTrue(
            wdd.matches_plugin("Yoast SEO", "yoast-seo"))

    def test_no_match(self):
        self.assertFalse(
            wdd.matches_plugin("gf", "gravity-forms"))
        self.assertFalse(
            wdd.matches_plugin("backup", "woocommerce"))

    def test_single_letter_prefix_needs_exact(self):
        self.assertFalse(wdd.matches_plugin("a", "akismet"))
        self.assertTrue(wdd.matches_plugin("a", "a"))

    def test_blank_value_never_matches(self):
        self.assertFalse(wdd.matches_plugin("", "woocommerce"))
        self.assertFalse(wdd.matches_plugin("woocommerce", ""))


class TestLargestTable(unittest.TestCase):
    """The largest-tables table ranking and status."""

    def test_ranked_by_total_size_desc(self):
        text = core_csv()
        text += table_row("wp_small", data="1.00", index="0.00")
        text += table_row("wp_large", data="50.00", index="10.00")
        tables, findings, summary = audit_text(text)
        ranked = summary["largest_tables"]
        self.assertEqual(ranked[0]["table"], "wp_large")
        self.assertEqual(ranked[0]["total_mb"], 60.00)
        self.assertEqual(ranked[-1]["table"], "wp_small")

    def test_tie_break_by_name(self):
        text = core_csv()
        text += table_row("wp_zeta", data="5.00", index="0.00")
        text += table_row("wp_alpha", data="5.00", index="0.00")
        tables, findings, summary = audit_text(text)
        ranked = [row["table"] for row in summary["largest_tables"]]
        self.assertLess(ranked.index("wp_alpha"),
                        ranked.index("wp_zeta"))

    def test_status_labels(self):
        text = core_csv()
        text += table_row(
            "wp_big", data="150.00", index="0.00",
            collation="utf8mb4_unicode_520_ci")
        text += table_row("wp_warn", overhead="11.00")
        tables, findings, summary = audit_text(text)
        by_name = {row["table"]: row
                   for row in summary["largest_tables"]}
        self.assertEqual(by_name["wp_big"]["status"], "high")
        self.assertEqual(by_name["wp_warn"]["status"], "medium")
        self.assertEqual(by_name["wp_posts"]["status"], "clean")

    def test_missing_sizes_sort_last(self):
        text = "table\nwp_posts\nwp_nosize\n"
        tables, findings, summary = audit_text(text)
        ranked = summary["largest_tables"]
        self.assertIsNone(ranked[-1]["total_mb"])


class TestTotals(unittest.TestCase):
    """Summary totals."""

    def test_totals_add_up(self):
        tables, findings, summary = audit_text(core_csv())
        self.assertEqual(summary["tables"], 12)
        self.assertEqual(summary["total_rows"], 1200)
        self.assertEqual(summary["total_data_mb"], 12.00)
        self.assertEqual(summary["total_index_mb"], 6.00)
        self.assertEqual(summary["total_overhead_mb"], 0.00)
        self.assertEqual(summary["total_size_mb"], 18.00)
        self.assertEqual(summary["innodb_tables"], 12)
        self.assertEqual(summary["myisam_tables"], 0)

    def test_myisam_count(self):
        text = core_csv() + table_row("wp_big", engine="MyISAM")
        tables, findings, summary = audit_text(text)
        self.assertEqual(summary["myisam_tables"], 1)
        self.assertEqual(summary["innodb_tables"], 12)


class TestSampleFiles(unittest.TestCase):
    """The shipped example files with exact counts."""

    def test_sample_counts(self):
        code, out, err = run_sample_file()
        self.assertEqual(code, 0)
        self.assertIn(
            "Tables: 24, findings: 28, errors: 19, warnings: 9",
            out)
        self.assertIn(
            "Rows: 649180, total size: 948.15 MB (data 776.05 MB, "
            "index 172.10 MB, overhead 38.31 MB), core tables: "
            "11 of 12, InnoDB: 23, MyISAM: 1", out)
        self.assertIn(
            "Oversized tables: 4, overhead: 2, MyISAM tables: 1, "
            "orphaned tables: 5, empty but large: 1, stale "
            "tables: 6, missing core tables: 1, duplicate "
            "prefixes: 1, collation mismatches: 1, index-heavy "
            "tables: 0, bad data: 6",
            out)

    def test_sample_check_exits_1(self):
        code, out, err = run_sample_file("--check")
        self.assertEqual(code, 1)

    def test_sample_boundary_rows(self):
        code, out, err = run_sample_file()
        self.assertIn("wp_woocommerce_sessions", out)
        lines = [line for line in out.splitlines()
                 if "wp_woocommerce_sessions" in line
                 and "ERROR" in line]
        self.assertEqual(lines, [])
        lines = [line for line in out.splitlines()
                 if "wp_rank_math_analytics" in line
                 and "WARNING" in line]
        self.assertEqual(lines, [])

    def test_clean_counts(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "clean.csv"), "--as-of", AS_OF])
        self.assertEqual(code, 0)
        self.assertIn(
            "Tables: 12, findings: 0, errors: 0, warnings: 0", out)
        self.assertIn(
            "Rows: 170290, total size: 172.40 MB (data 147.00 MB, "
            "index 25.40 MB, overhead 0.00 MB), core tables: "
            "12 of 12, InnoDB: 12, MyISAM: 0", out)
        self.assertIn("All tables clean.", out)

    def test_warnings_only_counts(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "warnings-only.csv"), "--as-of", AS_OF])
        self.assertEqual(code, 0)
        self.assertIn(
            "Tables: 12, findings: 3, errors: 0, warnings: 3",
            out)

    def test_warnings_only_check_and_strict(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "warnings-only.csv"), "--as-of", AS_OF,
             "--check"])
        self.assertEqual(code, 0)
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "warnings-only.csv"), "--as-of", AS_OF,
             "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_flag_max_table_mb_50(self):
        code, out, err = run_sample_file("--max-table-mb", "50")
        self.assertIn(
            "Tables: 24, findings: 31, errors: 22, warnings: 9",
            out)
        self.assertIn("Oversized tables: 7", out)

    def test_flag_max_overhead_mb_5(self):
        code, out, err = run_sample_file("--max-overhead-mb", "5")
        self.assertIn(
            "Tables: 24, findings: 29, errors: 19, warnings: 10",
            out)
        self.assertIn("overhead: 3", out)

    def test_flag_stale_days_30(self):
        code, out, err = run_sample_file("--stale-days", "30")
        self.assertIn(
            "Tables: 24, findings: 29, errors: 19, warnings: 10",
            out)
        self.assertIn("stale tables: 7", out)

    def test_flag_site_collation(self):
        code, out, err = run_sample_file(
            "--site-collation", "utf8mb4_unicode_520_ci")
        self.assertIn(
            "Tables: 24, findings: 50, errors: 19, warnings: 31",
            out)
        self.assertIn("collation mismatches: 23", out)

    def test_without_active_plugins(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "sample.csv"), "--as-of", AS_OF])
        self.assertEqual(code, 0)
        self.assertIn(
            "Tables: 24, findings: 23, errors: 14, warnings: 9",
            out)
        self.assertIn("orphaned tables: 0", out)


class TestCLI(unittest.TestCase):
    """CLI behaviour: JSON, output files, stdin, errors."""

    def test_json_mirrors_text(self):
        code, out, err = run_sample_file("--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["tables"], 24)
        self.assertEqual(len(report["findings"]), 28)
        self.assertEqual(report["errors"], 19)
        self.assertEqual(report["warnings"], 9)
        self.assertEqual(report["total_size_mb"], 948.15)
        self.assertEqual(report["oversized"], 4)
        self.assertEqual(report["orphaned"], 5)
        self.assertEqual(report["missing_core"], 1)
        self.assertEqual(report["largest_tables"][0]["table"],
                         "wp_postmeta")
        self.assertEqual(
            report["largest_tables"][0]["total_mb"], 275.05)

    def test_out_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "report.txt")
            code, out, err = run_sample_file("--out", path)
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(path, encoding="utf-8") as handle:
                content = handle.read()
            self.assertIn("Tables: 24, findings: 28", content)

    def test_stdin_input(self):
        code, out, err = run_cli(
            ["-", "--as-of", AS_OF], stdin_text=core_csv())
        self.assertEqual(code, 0)
        self.assertIn("Tables: 12, findings: 0", out)

    def test_missing_file_exits_2(self):
        code, out, err = run_cli(["no-such-file.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_bad_as_of_exits_2(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "clean.csv"), "--as-of", "not-a-date"])
        self.assertEqual(code, 2)
        self.assertIn("--as-of", err)

    def test_missing_active_plugins_file_exits_2(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "clean.csv"), "--as-of", AS_OF,
             "--active-plugins", "no-such-plugins.txt"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_bad_flag_value_exits_2(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "clean.csv"), "--max-table-mb", "zero"])
        self.assertEqual(code, 2)

    def test_check_without_errors_exits_0(self):
        code, out, err = run_cli(
            [os.path.join(EXAMPLES, "clean.csv"), "--as-of", AS_OF, "--check"])
        self.assertEqual(code, 0)

    def test_version(self):
        self.assertEqual(wdd.__version__, "1.0.0")


if __name__ == "__main__":
    unittest.main()
