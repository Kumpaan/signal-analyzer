"""Unit tests for SignalScope offline analytics and SQLite storage."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from signal_analyzer.analytics import analyze_person
from signal_analyzer.models import Interaction, Person
from signal_analyzer.storage import Storage


class TestSignalScopeAnalyticsAndStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_signals.db"
        self.storage = Storage(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_empty_person_report(self) -> None:
        p = self.storage.save_person(Person(id=None, name="Alex", is_primary=True))
        rep = analyze_person(p, [])
        self.assertEqual(rep.total_count, 0)
        self.assertEqual(rep.mixed_signal_index, 0)
        self.assertEqual(rep.interest_score, 0)
        self.assertTrue(len(rep.insights) >= 1)

    def test_consistently_warm_scores_low_mixed_high_interest(self) -> None:
        p = Person(id=1, name="SteadyWarm")
        items = [
            Interaction(1, 1, "2026-11-01 18:00", "Coffee", "in_person_1on1", "her", 5, 5, "fast", "kept", "calm",
                        ["Initiated contact", "Suggested next plan"]),
            Interaction(2, 1, "2026-11-04 19:00", "Text chat", "text", "her", 4, 5, "fast", "na", "calm",
                        ["High-effort / enthusiastic reply"]),
            Interaction(3, 1, "2026-11-08 20:00", "Dinner", "in_person_1on1", "me", 5, 5, "instant", "kept", "calm",
                        ["Extended hangout", "Physical closeness / touch"]),
            Interaction(4, 1, "2026-11-12 18:00", "Rescheduled clearly", "plans", "her", 4, 5, "fast", "rescheduled_clear", "calm",
                        ["Suggested next plan"]),
        ]
        rep = analyze_person(p, items)
        self.assertGreaterEqual(rep.interest_score, 80)
        self.assertLessEqual(rep.mixed_signal_index, 25)
        self.assertGreaterEqual(rep.consistency_score, 80)
        self.assertEqual(rep.plan_stats.follow_through_rate, 100.0)
        self.assertIn("green lights", rep.bottom_line_headline.lower())

    def test_consistently_cold_is_not_classified_as_mixed(self) -> None:
        p = Person(id=2, name="ConsistentlyCold")
        items = [
            Interaction(1, 2, "2026-11-01 12:00", "Text 1", "text", "me", 2, 4, "slow", "na", "calm", ["Short / dry replies"]),
            Interaction(2, 2, "2026-11-05 14:00", "Invite", "plans", "me", 2, 5, "slow", "declined_clear", "calm", ["Avoided 1-on-1 time"]),
            Interaction(3, 2, "2026-11-10 15:00", "Hallway chat", "in_person_group", "mutual", 2, 4, "na", "na", "calm", []),
            Interaction(4, 2, "2026-11-15 18:00", "Text 2", "text", "me", 1, 4, "ghosted", "na", "calm", ["Left on read"]),
        ]
        rep = analyze_person(p, items)
        self.assertLessEqual(rep.mixed_signal_index, 34)
        self.assertLessEqual(rep.interest_score, 30)
        self.assertIn("low romantic signal", rep.bottom_line_headline.lower())

    def test_hot_and_cold_whiplash_and_channel_gap(self) -> None:
        p = Person(id=3, name="Whiplash")
        items = [
            Interaction(1, 3, "2026-11-01 17:00", "Hangout 1", "in_person_1on1", "mutual", 5, 3, "na", "kept", "calm",
                        ["Playful teasing / flirting", "Physical closeness / touch"]),
            Interaction(2, 3, "2026-11-03 21:00", "Text", "text", "me", 1, 1, "ghosted", "na", "anxious",
                        ["Hot then suddenly distant", "Left on read"]),
            Interaction(3, 3, "2026-11-06 18:00", "Walk together", "in_person_1on1", "her", 5, 3, "na", "na", "calm",
                        ["Initiated contact", "Complimented me"]),
            Interaction(4, 3, "2026-11-08 15:00", "Cancelled plan", "plans", "me", 2, 2, "slow", "cancelled", "anxious",
                        ["Cancelled / flaked", "Vague about meeting up"]),
            Interaction(5, 3, "2026-11-11 22:00", "Late DM", "social", "her", 4, 2, "instant", "na", "calm",
                        ["Warm mainly late / when bored"]),
            Interaction(6, 3, "2026-11-13 13:00", "Weekend plan", "plans", "me", 2, 1, "very_slow", "vague", "anxious",
                        ["Vague about meeting up", "Warm in person, cold over text"]),
        ]
        rep = analyze_person(p, items)
        self.assertGreaterEqual(rep.mixed_signal_index, 65)
        self.assertGreaterEqual(rep.reversal_count, 3)
        self.assertIsNotNone(rep.in_person_vs_digital_gap)
        assert rep.in_person_vs_digital_gap is not None
        self.assertGreater(rep.in_person_vs_digital_gap[2], 1.5)
        self.assertIsNotNone(rep.plan_stats.follow_through_rate)
        assert rep.plan_stats.follow_through_rate is not None
        self.assertLess(rep.plan_stats.follow_through_rate, 50.0)
        # Anxious bias check should notice gap between calm (5.0) and anxious (1.67)
        self.assertIsNotNone(rep.bias_check.calm_avg)
        self.assertIsNotNone(rep.bias_check.anxious_avg)

    def test_demo_seed_crud_and_exports(self) -> None:
        seeded = self.storage.seed_demo_data()
        self.assertEqual(len(seeded), 2)
        self.assertTrue(self.storage.has_demo_data())

        maya = seeded[0]
        claire = seeded[1]
        assert maya.id is not None and claire.id is not None

        maya_rep = analyze_person(maya, self.storage.list_interactions(maya.id))
        claire_rep = analyze_person(claire, self.storage.list_interactions(claire.id))

        # Maya [Demo] should clearly score much higher on Mixed Signal Index than Claire [Demo]
        self.assertGreater(maya_rep.mixed_signal_index, claire_rep.mixed_signal_index + 30)
        self.assertGreater(claire_rep.consistency_score, maya_rep.consistency_score + 20)

        # Test JSON & CSV export
        json_out = Path(self._tmp.name) / "out.json"
        csv_out = Path(self._tmp.name) / "out.csv"
        self.storage.export_json(json_out)
        self.storage.export_csv(csv_out)

        parsed_json = json.loads(json_out.read_text(encoding="utf-8"))
        self.assertEqual(len(parsed_json["people"]), 2)
        with csv_out.open("r", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(len(rows), 1 + maya_rep.total_count + claire_rep.total_count)

        # Clear demo should leave real profiles untouched
        real = self.storage.save_person(Person(id=None, name="RealPerson", is_primary=True))
        self.storage.clear_demo_data()
        remaining = self.storage.list_people()
        self.assertEqual([p.id for p in remaining], [real.id])
        self.assertFalse(self.storage.has_demo_data())


if __name__ == "__main__":
    unittest.main()
