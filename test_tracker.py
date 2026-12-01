"""Tests for the job application tracker."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from tracker import (
    add_application,
    build_report,
    filter_by_status,
    import_applications,
    load_applications,
    needs_follow_up,
    next_id,
    update_status,
)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "applications.csv"

    def tearDown(self):
        self.folder.cleanup()

    def test_next_id_starts_at_one(self):
        self.assertEqual(next_id([]), 1)

    def test_next_id_uses_highest_number(self):
        applications = [{"id": "2"}, {"id": "7"}]
        self.assertEqual(next_id(applications), 8)

    def test_add_application_saves_a_new_record(self):
        add_application(self.path, "Acme", "Analyst", "Reed", "Test note")
        saved = load_applications(self.path)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["company"], "Acme")
        self.assertEqual(saved[0]["status"], "Applied")

    def test_update_status_changes_the_record(self):
        add_application(self.path, "Acme", "Analyst", "Reed", "")
        update_status(self.path, "1", "Offer")
        saved = load_applications(self.path)
        self.assertEqual(saved[0]["status"], "Offer")

    def test_update_status_returns_none_for_unknown_id(self):
        add_application(self.path, "Acme", "Analyst", "Reed", "")
        self.assertIsNone(update_status(self.path, "9", "Offer"))

    def test_filter_by_status_keeps_only_matching_records(self):
        applications = [
            {"id": "1", "status": "Applied"},
            {"id": "2", "status": "Rejected"},
            {"id": "3", "status": "Rejected"},
        ]
        result = filter_by_status(applications, "Rejected")
        self.assertEqual([app["id"] for app in result], ["2", "3"])

    def test_filter_by_status_returns_empty_list_when_no_match(self):
        applications = [{"id": "1", "status": "Applied"}]
        self.assertEqual(filter_by_status(applications, "Offer"), [])

    def write_source_file(self, text):
        source = Path(self.folder.name) / "old_applications.csv"
        source.write_text(text, encoding="utf-8")
        return source

    def test_import_applications_adds_rows_with_new_ids(self):
        add_application(self.path, "Acme", "Analyst", "Reed", "")
        source = self.write_source_file(
            "id,company,role,status\n1,Beta Ltd,Data Officer,Rejected\n2,Gamma Co,MI Analyst,Applied\n"
        )
        count = import_applications(self.path, source)
        saved = load_applications(self.path)
        self.assertEqual(count, 2)
        self.assertEqual([app["id"] for app in saved], ["1", "2", "3"])
        self.assertEqual(saved[1]["company"], "Beta Ltd")
        self.assertEqual(saved[1]["status"], "Rejected")

    def test_import_applications_fixes_missing_or_unknown_status(self):
        source = self.write_source_file("company,role,status\nBeta Ltd,Data Officer,\nGamma Co,MI Analyst,Waiting\n")
        import_applications(self.path, source)
        saved = load_applications(self.path)
        self.assertEqual([app["status"] for app in saved], ["Applied", "Applied"])
        self.assertEqual(saved[0]["source"], "")

    def test_needs_follow_up_finds_old_applied_records(self):
        applications = [
            {"id": "1", "status": "Applied", "applied_date": "2026-11-10"},
            {"id": "2", "status": "Applied", "applied_date": "2026-11-25"},
            {"id": "3", "status": "Rejected", "applied_date": "2026-10-01"},
            {"id": "4", "status": "Applied", "applied_date": "2026-11-17"},
        ]
        result = needs_follow_up(applications, date(2026, 12, 1))
        self.assertEqual([app["id"] for app in result], ["1", "4"])

    def test_needs_follow_up_skips_missing_or_unreadable_dates(self):
        applications = [
            {"id": "1", "status": "Applied", "applied_date": ""},
            {"id": "2", "status": "Applied", "applied_date": "17 Aug 2026"},
        ]
        self.assertEqual(needs_follow_up(applications, date(2026, 12, 1)), [])

    def make_application(self, app_id, company, status, applied_date):
        return {"id": app_id, "company": company, "role": "Analyst", "status": status, "applied_date": applied_date}

    def test_build_report_shows_totals_and_follow_ups(self):
        applications = [
            self.make_application("1", "Acme", "Applied", "2026-11-01"),
            self.make_application("2", "Beta Ltd", "Rejected", "2026-11-05"),
            self.make_application("3", "Gamma Co", "Applied", "2026-11-28"),
        ]
        report = build_report(applications, date(2026, 12, 1))
        self.assertIn("Total applications: 3.", report)
        self.assertIn("<tr><td>Applied</td><td>2</td></tr>", report)
        self.assertIn("<li>Acme - Analyst (applied 2026-11-01)</li>", report)
        self.assertNotIn("<li>Gamma Co", report)

    def test_build_report_escapes_special_characters(self):
        applications = [self.make_application("1", "Smith & Sons <Ltd>", "Offer", "2026-11-01")]
        report = build_report(applications, date(2026, 12, 1))
        self.assertIn("Smith &amp; Sons &lt;Ltd&gt;", report)
        self.assertNotIn("<Ltd>", report)


if __name__ == "__main__":
    unittest.main()