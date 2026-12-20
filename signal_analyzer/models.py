"""Domain models, constants, and tag taxonomy for SignalScope."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


CHANNELS: list[tuple[str, str]] = [
    ("in_person_1on1", "In-Person (1-on-1)"),
    ("in_person_group", "In-Person (Group)"),
    ("text", "Text / Chat"),
    ("call", "Call / Voice / Video"),
    ("social", "Social Media"),
    ("plans", "Plans / Scheduling"),
]
CHANNEL_LABELS: dict[str, str] = dict(CHANNELS)
IN_PERSON_CHANNELS: set[str] = {"in_person_1on1", "in_person_group"}
DIGITAL_CHANNELS: set[str] = {"text", "social"}

INITIATORS: list[tuple[str, str]] = [
    ("her", "Her"),
    ("me", "Me"),
    ("mutual", "Mutual / Coincidence"),
]
INITIATOR_LABELS: dict[str, str] = dict(INITIATORS)

REPLY_DELAYS: list[tuple[str, str]] = [
    ("na", "N/A (Live / In-Person)"),
    ("instant", "Instant (< 15 min)"),
    ("fast", "Fast (15m – 1h)"),
    ("normal", "Normal (1h – 6h)"),
    ("slow", "Slow (6h – 24h)"),
    ("very_slow", "Very Slow (1 – 3 days)"),
    ("ghosted", "No Reply / Ghosted (3d+)"),
]
REPLY_DELAY_LABELS: dict[str, str] = dict(REPLY_DELAYS)
REPLY_DELAY_ORDER: dict[str, int] = {k: i for i, (k, _) in enumerate(REPLY_DELAYS)}

PLAN_OUTCOMES: list[tuple[str, str]] = [
    ("na", "N/A (No plan involved)"),
    ("accepted", "Accepted enthusiastically"),
    ("kept", "Plan kept / showed up"),
    ("rescheduled_clear", "Rescheduled (proposed new time)"),
    ("rescheduled_vague", "Rescheduled (vague, no new time)"),
    ("vague", "Left vague / avoided"),
    ("cancelled", "Cancelled / flaked"),
    ("declined_clear", "Declined clearly & respectfully"),
]
PLAN_OUTCOME_LABELS: dict[str, str] = dict(PLAN_OUTCOMES)
POSITIVE_PLAN_OUTCOMES: set[str] = {"accepted", "kept", "rescheduled_clear"}
NEGATIVE_PLAN_OUTCOMES: set[str] = {"rescheduled_vague", "vague", "cancelled"}

USER_STATES: list[tuple[str, str]] = [
    ("calm", "Calm / Grounded"),
    ("neutral", "Neutral"),
    ("anxious", "Anxious / Overthinking"),
]
USER_STATE_LABELS: dict[str, str] = dict(USER_STATES)

WARMTH_LABELS: dict[int, str] = {
    1: "Cold / Distant",
    2: "Lukewarm / Polite",
    3: "Neutral / Friendly",
    4: "Warm / Engaged",
    5: "Very Warm / Flirty",
}

CLARITY_LABELS: dict[int, str] = {
    1: "Very Ambiguous",
    2: "Hard to Read",
    3: "Somewhat Clear",
    4: "Mostly Clear",
    5: "Crystal Clear",
}

SIGNAL_TAGS: dict[str, list[str]] = {
    "warm": [
        "Initiated contact",
        "Playful teasing / flirting",
        "Physical closeness / touch",
        "Prolonged eye contact",
        "Asked personal questions",
        "Remembered small details",
        "Extended hangout",
        "Suggested next plan",
        "Complimented me",
        "High-effort / enthusiastic reply",
    ],
    "mixed": [
        "Warm in person, cold over text",
        "Hot then suddenly distant",
        "Flirty then strictly friendly",
        "Active online, slow to reply",
        "Vague about meeting up",
        "Friendly to everyone equally",
        "Mixed body language",
        "Warm mainly late / when bored",
    ],
    "cooling": [
        "Short / dry replies",
        "Cancelled / flaked",
        "Avoided 1-on-1 time",
        "Left on read",
        "Mentioned other guys / dates",
        "Pulled back physically",
        "Only reached out for a favor",
        "Shut down flirting",
    ],
}

TAG_CATEGORY_LOOKUP: dict[str, str] = {
    tag: category
    for category, tags in SIGNAL_TAGS.items()
    for tag in tags
}


@dataclass
class Person:
    id: Optional[int]
    name: str
    relationship_context: str = ""
    is_primary: bool = False
    is_baseline: bool = False
    is_demo: bool = False
    notes: str = ""
    created_at: str = ""


@dataclass
class Interaction:
    id: Optional[int]
    person_id: int
    timestamp: str  # ISO format YYYY-MM-DD HH:MM
    title: str
    channel: str = "text"
    initiator: str = "me"
    warmth: int = 3
    clarity: int = 3
    reply_delay: str = "na"
    plan_outcome: str = "na"
    user_state: str = "neutral"
    tags: list[str] = field(default_factory=list)
    notes: str = ""
    created_at: str = ""
