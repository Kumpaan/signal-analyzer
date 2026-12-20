"""Local SQLite persistence, JSON/CSV export, and realistic demo seeding."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .models import (
    CHANNEL_LABELS,
    INITIATOR_LABELS,
    Interaction,
    PLAN_OUTCOME_LABELS,
    Person,
    REPLY_DELAY_LABELS,
    USER_STATE_LABELS,
)


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "signals.db"


class Storage:
    """Thread-safe local SQLite storage for people and interaction logs."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS people (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    relationship_context TEXT NOT NULL DEFAULT '',
                    is_primary INTEGER NOT NULL DEFAULT 0,
                    is_baseline INTEGER NOT NULL DEFAULT 0,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    person_id INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    title TEXT NOT NULL,
                    channel TEXT NOT NULL DEFAULT 'text',
                    initiator TEXT NOT NULL DEFAULT 'me',
                    warmth INTEGER NOT NULL DEFAULT 3 CHECK (warmth BETWEEN 1 AND 5),
                    clarity INTEGER NOT NULL DEFAULT 3 CHECK (clarity BETWEEN 1 AND 5),
                    reply_delay TEXT NOT NULL DEFAULT 'na',
                    plan_outcome TEXT NOT NULL DEFAULT 'na',
                    user_state TEXT NOT NULL DEFAULT 'neutral',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (person_id) REFERENCES people(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_interactions_person_ts
                    ON interactions(person_id, timestamp);
                """
            )

    # ── People CRUD ──────────────────────────────────────────────────────

    def list_people(self) -> list[Person]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM people
                ORDER BY is_primary DESC, is_demo ASC, LOWER(name) ASC
                """
            ).fetchall()
        return [self._row_to_person(r) for r in rows]

    def get_person(self, person_id: int) -> Optional[Person]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM people WHERE id = ?", (person_id,)
            ).fetchone()
        return self._row_to_person(row) if row else None

    def save_person(self, person: Person) -> Person:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            if person.is_primary:
                conn.execute("UPDATE people SET is_primary = 0")

            if person.id is None:
                cur = conn.execute(
                    """
                    INSERT INTO people (
                        name, relationship_context, is_primary, is_baseline,
                        is_demo, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        person.name.strip(),
                        person.relationship_context.strip(),
                        int(person.is_primary),
                        int(person.is_baseline),
                        int(person.is_demo),
                        person.notes.strip(),
                        person.created_at or now,
                    ),
                )
                person.id = int(cur.lastrowid)
                person.created_at = person.created_at or now
            else:
                conn.execute(
                    """
                    UPDATE people
                    SET name = ?, relationship_context = ?, is_primary = ?,
                        is_baseline = ?, is_demo = ?, notes = ?
                    WHERE id = ?
                    """,
                    (
                        person.name.strip(),
                        person.relationship_context.strip(),
                        int(person.is_primary),
                        int(person.is_baseline),
                        int(person.is_demo),
                        person.notes.strip(),
                        person.id,
                    ),
                )
        return person

    def set_primary_person(self, person_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE people SET is_primary = 0")
            conn.execute("UPDATE people SET is_primary = 1 WHERE id = ?", (person_id,))

    def delete_person(self, person_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM people WHERE id = ?", (person_id,))

    def has_demo_data(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM people WHERE is_demo = 1").fetchone()
        return bool(row and row["c"] > 0)

    def clear_demo_data(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM people WHERE is_demo = 1")
            return cur.rowcount

    # ── Interactions CRUD ────────────────────────────────────────────────

    def list_interactions(
        self,
        person_id: Optional[int] = None,
        descending: bool = False,
    ) -> list[Interaction]:
        order = "DESC" if descending else "ASC"
        with self._connect() as conn:
            if person_id is None:
                rows = conn.execute(
                    f"SELECT * FROM interactions ORDER BY timestamp {order}, id {order}"
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT * FROM interactions
                    WHERE person_id = ?
                    ORDER BY timestamp {order}, id {order}
                    """,
                    (person_id,),
                ).fetchall()
        return [self._row_to_interaction(r) for r in rows]

    def get_interaction(self, interaction_id: int) -> Optional[Interaction]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM interactions WHERE id = ?", (interaction_id,)
            ).fetchone()
        return self._row_to_interaction(row) if row else None

    def save_interaction(self, item: Interaction) -> Interaction:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tags_json = json.dumps(list(dict.fromkeys(item.tags)))
        warmth = max(1, min(5, int(item.warmth)))
        clarity = max(1, min(5, int(item.clarity)))
        with self._connect() as conn:
            if item.id is None:
                cur = conn.execute(
                    """
                    INSERT INTO interactions (
                        person_id, timestamp, title, channel, initiator,
                        warmth, clarity, reply_delay, plan_outcome,
                        user_state, tags_json, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.person_id,
                        item.timestamp.strip(),
                        item.title.strip(),
                        item.channel,
                        item.initiator,
                        warmth,
                        clarity,
                        item.reply_delay,
                        item.plan_outcome,
                        item.user_state,
                        tags_json,
                        item.notes.strip(),
                        item.created_at or now,
                    ),
                )
                item.id = int(cur.lastrowid)
                item.created_at = item.created_at or now
            else:
                conn.execute(
                    """
                    UPDATE interactions
                    SET person_id = ?, timestamp = ?, title = ?, channel = ?,
                        initiator = ?, warmth = ?, clarity = ?, reply_delay = ?,
                        plan_outcome = ?, user_state = ?, tags_json = ?, notes = ?
                    WHERE id = ?
                    """,
                    (
                        item.person_id,
                        item.timestamp.strip(),
                        item.title.strip(),
                        item.channel,
                        item.initiator,
                        warmth,
                        clarity,
                        item.reply_delay,
                        item.plan_outcome,
                        item.user_state,
                        tags_json,
                        item.notes.strip(),
                        item.id,
                    ),
                )
        return item

    def delete_interaction(self, interaction_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM interactions WHERE id = ?", (interaction_id,))

    def interaction_counts_by_person(self) -> dict[int, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT person_id, COUNT(*) AS c FROM interactions GROUP BY person_id"
            ).fetchall()
        return {int(r["person_id"]): int(r["c"]) for r in rows}

    # ── Export / Import ──────────────────────────────────────────────────

    def export_json(self, output_path: Path | str, person_id: Optional[int] = None) -> None:
        people = [self.get_person(person_id)] if person_id is not None else self.list_people()
        people = [p for p in people if p is not None]
        payload = {
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "app": "SignalScope",
            "people": [],
        }
        for p in people:
            items = self.list_interactions(p.id, descending=False)
            payload["people"].append(
                {
                    "name": p.name,
                    "relationship_context": p.relationship_context,
                    "is_primary": p.is_primary,
                    "is_baseline": p.is_baseline,
                    "notes": p.notes,
                    "interactions": [
                        {
                            "timestamp": it.timestamp,
                            "title": it.title,
                            "channel": it.channel,
                            "initiator": it.initiator,
                            "warmth": it.warmth,
                            "clarity": it.clarity,
                            "reply_delay": it.reply_delay,
                            "plan_outcome": it.plan_outcome,
                            "user_state": it.user_state,
                            "tags": it.tags,
                            "notes": it.notes,
                        }
                        for it in items
                    ],
                }
            )
        Path(output_path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def export_csv(self, output_path: Path | str, person_id: Optional[int] = None) -> None:
        people_map = {p.id: p.name for p in self.list_people()}
        items = self.list_interactions(person_id=person_id, descending=False)
        with Path(output_path).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "person",
                    "timestamp",
                    "title",
                    "channel",
                    "initiator",
                    "warmth",
                    "clarity",
                    "reply_delay",
                    "plan_outcome",
                    "user_state",
                    "tags",
                    "notes",
                ]
            )
            for it in items:
                writer.writerow(
                    [
                        people_map.get(it.person_id, ""),
                        it.timestamp,
                        it.title,
                        CHANNEL_LABELS.get(it.channel, it.channel),
                        INITIATOR_LABELS.get(it.initiator, it.initiator),
                        it.warmth,
                        it.clarity,
                        REPLY_DELAY_LABELS.get(it.reply_delay, it.reply_delay),
                        PLAN_OUTCOME_LABELS.get(it.plan_outcome, it.plan_outcome),
                        USER_STATE_LABELS.get(it.user_state, it.user_state),
                        "; ".join(it.tags),
                        it.notes,
                    ]
                )

    # ── Demo Data Generator ──────────────────────────────────────────────

    def seed_demo_data(self) -> list[Person]:
        """Populate realistic, clearly tagged [Demo] profiles for exploration."""
        self.clear_demo_data()
        now = datetime.now().replace(minute=0, second=0, microsecond=0)

        def ts(days_ago: int, hour: int = 19) -> str:
            return (now - timedelta(days=days_ago)).replace(hour=hour).strftime("%Y-%m-%d %H:%M")

        has_real_primary = any(p.is_primary and not p.is_demo for p in self.list_people())

        maya = self.save_person(
            Person(
                id=None,
                name="Maya [Demo]",
                relationship_context="Classmate / friend-of-friend — primary mixed-signals example",
                is_primary=not has_real_primary,
                is_baseline=False,
                is_demo=True,
                notes="Super engaging in person, unpredictable over text and plans.",
            )
        )
        claire = self.save_person(
            Person(
                id=None,
                name="Claire [Demo]",
                relationship_context="Met at coffee shop — consistent warm baseline",
                is_primary=False,
                is_baseline=True,
                is_demo=True,
                notes="Included as a steady, clear-interest baseline for comparison.",
            )
        )

        maya_events = [
            (28, 16, "Coffee after lecture", "in_person_1on1", "mutual", 5, 4, "na", "kept", "calm",
             ["Extended hangout", "Prolonged eye contact", "Playful teasing / flirting", "Asked personal questions"],
             "Stayed an extra hour past when she said she had to leave. Easy chemistry."),
            (26, 21, "Follow-up meme & text", "text", "me", 2, 2, "very_slow", "na", "neutral",
             ["Short / dry replies", "Active online, slow to reply"],
             "Took 30 hours to reply 'haha nice', even though she posted two stories."),
            (23, 18, "Group study session", "in_person_group", "mutual", 4, 3, "na", "na", "calm",
             ["Physical closeness / touch", "Playful teasing / flirting", "Friendly to everyone equally"],
             "Sat right next to me and leaned on my shoulder laughing, then barely said bye."),
            (21, 14, "Asked about Friday drinks", "plans", "me", 3, 2, "slow", "vague", "anxious",
             ["Vague about meeting up", "Warm in person, cold over text"],
             "Said 'ooh maybe! let me see how my week looks' and never followed up."),
            (18, 23, "Late night voice note", "text", "her", 5, 3, "instant", "na", "calm",
             ["Initiated contact", "High-effort / enthusiastic reply", "Warm mainly late / when bored", "Remembered small details"],
             "Out of nowhere sent a 3-minute voice note referencing a band I mentioned weeks ago."),
            (16, 12, "Replied to her voice note", "text", "me", 2, 1, "ghosted", "na", "anxious",
             ["Hot then suddenly distant", "Left on read"],
             "Matched her energy, asked a follow-up question, left on read for 4 days."),
            (12, 17, "Walked back from campus together", "in_person_1on1", "her", 5, 4, "na", "na", "calm",
             ["Initiated contact", "Extended hangout", "Complimented me", "Physical closeness / touch"],
             "Caught up to me intentionally, complimented my jacket, joked about grabbing ramen soon."),
            (10, 15, "Pinned down ramen for Thursday", "plans", "me", 4, 4, "fast", "accepted", "calm",
             ["High-effort / enthusiastic reply"],
             "Replied in 20 mins: 'YES I've been craving ramen all week!'"),
            (8, 16, "Thursday afternoon text", "plans", "her", 2, 2, "normal", "rescheduled_vague", "anxious",
             ["Cancelled / flaked", "Vague about meeting up", "Hot then suddenly distant"],
             "Cancelled 2 hours before ('super drained today, rain check soon?'), didn't suggest another day."),
            (5, 20, "Birthday party (group)", "in_person_group", "mutual", 4, 2, "na", "na", "neutral",
             ["Prolonged eye contact", "Flirty then strictly friendly", "Mentioned other guys / dates"],
             "Flirty during the first hour, then casually brought up a hinge date she went on last month."),
            (3, 19, "Replied to my story", "social", "her", 4, 3, "fast", "na", "calm",
             ["Initiated contact", "Playful teasing / flirting"],
             "Replied with a teasing comment and back-and-forth banter for 20 minutes."),
            (1, 13, "Texted asking if free this weekend", "plans", "me", 2, 2, "slow", "vague", "anxious",
             ["Short / dry replies", "Vague about meeting up", "Warm in person, cold over text"],
             "14 hours later: 'probably super busy with family stuff, we'll see!'"),
        ]

        for (days_ago, hour, title, channel, init, w, c, delay, plan, state, tags, notes) in maya_events:
            self.save_interaction(
                Interaction(
                    id=None,
                    person_id=maya.id,  # type: ignore[arg-type]
                    timestamp=ts(days_ago, hour),
                    title=title,
                    channel=channel,
                    initiator=init,
                    warmth=w,
                    clarity=c,
                    reply_delay=delay,
                    plan_outcome=plan,
                    user_state=state,
                    tags=tags,
                    notes=notes,
                )
            )

        claire_events = [
            (22, 15, "First coffee hangout", "in_person_1on1", "mutual", 4, 4, "na", "kept", "calm",
             ["Asked personal questions", "Extended hangout"],
             "Easy conversation, no weird games."),
            (19, 18, "Texted a book recommendation", "text", "her", 4, 4, "normal", "na", "calm",
             ["Initiated contact", "Remembered small details", "High-effort / enthusiastic reply"],
             "Sent a thoughtful message about something we talked about."),
            (14, 19, "Dinner & walk", "in_person_1on1", "me", 5, 5, "fast", "kept", "calm",
             ["Suggested next plan", "Physical closeness / touch", "Complimented me"],
             "Confirmed earlier in the day and suggested going to an exhibit next week."),
            (9, 11, "Had to move Saturday plan", "plans", "her", 4, 5, "fast", "rescheduled_clear", "calm",
             ["Suggested next plan", "High-effort / enthusiastic reply"],
             "Apologized early and immediately offered Sunday afternoon instead."),
            (6, 15, "Sunday art exhibit", "in_person_1on1", "her", 5, 5, "na", "kept", "calm",
             ["Initiated contact", "Extended hangout", "Playful teasing / flirting"],
             "Super consistent warmth in person and over text."),
            (2, 20, "Quick evening call", "call", "her", 4, 5, "fast", "na", "calm",
             ["Initiated contact", "Asked personal questions"],
             "Chatted for 25 minutes before bed, confirmed next Friday."),
        ]

        for (days_ago, hour, title, channel, init, w, c, delay, plan, state, tags, notes) in claire_events:
            self.save_interaction(
                Interaction(
                    id=None,
                    person_id=claire.id,  # type: ignore[arg-type]
                    timestamp=ts(days_ago, hour),
                    title=title,
                    channel=channel,
                    initiator=init,
                    warmth=w,
                    clarity=c,
                    reply_delay=delay,
                    plan_outcome=plan,
                    user_state=state,
                    tags=tags,
                    notes=notes,
                )
            )

        return [maya, claire]

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_person(row: sqlite3.Row) -> Person:
        return Person(
            id=int(row["id"]),
            name=str(row["name"]),
            relationship_context=str(row["relationship_context"]),
            is_primary=bool(row["is_primary"]),
            is_baseline=bool(row["is_baseline"]),
            is_demo=bool(row["is_demo"]),
            notes=str(row["notes"]),
            created_at=str(row["created_at"]),
        )

    @staticmethod
    def _row_to_interaction(row: sqlite3.Row) -> Interaction:
        try:
            tags = json.loads(row["tags_json"])
            if not isinstance(tags, list):
                tags = []
        except (ValueError, TypeError):
            tags = []
        return Interaction(
            id=int(row["id"]),
            person_id=int(row["person_id"]),
            timestamp=str(row["timestamp"]),
            title=str(row["title"]),
            channel=str(row["channel"]),
            initiator=str(row["initiator"]),
            warmth=int(row["warmth"]),
            clarity=int(row["clarity"]),
            reply_delay=str(row["reply_delay"]),
            plan_outcome=str(row["plan_outcome"]),
            user_state=str(row["user_state"]),
            tags=[str(t) for t in tags],
            notes=str(row["notes"]),
            created_at=str(row["created_at"]),
        )
