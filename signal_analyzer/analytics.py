"""Offline statistical & heuristic analytics engine for mixed-signal journals."""

from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .models import (
    CHANNEL_LABELS,
    DIGITAL_CHANNELS,
    IN_PERSON_CHANNELS,
    Interaction,
    NEGATIVE_PLAN_OUTCOMES,
    POSITIVE_PLAN_OUTCOMES,
    Person,
    REPLY_DELAY_LABELS,
    REPLY_DELAY_ORDER,
    TAG_CATEGORY_LOOKUP,
)


@dataclass
class TimelinePoint:
    interaction: Interaction
    dt: datetime
    rolling_warmth: float
    step_delta: int
    is_whiplash: bool


@dataclass
class ChannelStat:
    channel: str
    label: str
    count: int
    avg_warmth: float
    avg_clarity: float
    warmth_std: float


@dataclass
class ReplyDelayStat:
    delay: str
    label: str
    count: int
    avg_warmth: float


@dataclass
class PlanStats:
    total: int
    positive: int
    negative: int
    declined_clear: int
    follow_through_rate: Optional[float]  # 0..100 or None if no accountable plans


@dataclass
class TagSummary:
    warm_count: int
    mixed_count: int
    cooling_count: int
    top_warm: list[tuple[str, int]]
    top_mixed: list[tuple[str, int]]
    top_cooling: list[tuple[str, int]]


@dataclass
class BiasCheck:
    calm_avg: Optional[float]
    neutral_avg: Optional[float]
    anxious_avg: Optional[float]
    anxious_count: int
    note: str


@dataclass
class Insight:
    severity: str  # "positive" | "mixed" | "caution" | "info"
    title: str
    detail: str


@dataclass
class AnalysisReport:
    person: Person
    total_count: int
    date_span_days: float
    avg_warmth: float
    weighted_warmth: float
    interest_score: int
    avg_clarity: float
    warmth_std: float
    avg_step_swing: float
    max_step_swing: int
    reversal_count: int
    reversal_rate: float
    mixed_signal_index: int
    mixed_signal_label: str
    mixed_components: dict[str, int]
    consistency_score: int
    initiation_counts: dict[str, int]
    initiation_her_pct: Optional[float]
    plan_stats: PlanStats
    channel_stats: list[ChannelStat]
    in_person_vs_digital_gap: Optional[tuple[float, float, float]]
    one_on_one_vs_group_gap: Optional[tuple[float, float, float]]
    reply_delay_stats: list[ReplyDelayStat]
    trend_slope_per_week: Optional[float]
    trend_label: str
    recent_vs_earlier: Optional[tuple[float, float]]
    tag_summary: TagSummary
    bias_check: BiasCheck
    timeline_points: list[TimelinePoint]
    insights: list[Insight] = field(default_factory=list)
    bottom_line_headline: str = ""
    bottom_line_summary: str = ""
    suggested_next_step: str = ""


def parse_timestamp(ts: str) -> datetime:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(ts.strip(), fmt)
        except ValueError:
            continue
    return datetime.now()


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _linear_slope(xs: list[float], ys: list[float]) -> Optional[float]:
    if len(xs) < 3:
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom < 1e-9:
        return None
    numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    return numer / denom


def analyze_person(person: Person, interactions: list[Interaction]) -> AnalysisReport:
    """Compute full offline statistical & pattern analysis for one person."""
    parsed = sorted(
        [(parse_timestamp(it.timestamp), it) for it in interactions],
        key=lambda pair: (pair[0], pair[1].id or 0),
    )
    n = len(parsed)

    if n == 0:
        return AnalysisReport(
            person=person,
            total_count=0,
            date_span_days=0.0,
            avg_warmth=0.0,
            weighted_warmth=0.0,
            interest_score=0,
            avg_clarity=0.0,
            warmth_std=0.0,
            avg_step_swing=0.0,
            max_step_swing=0,
            reversal_count=0,
            reversal_rate=0.0,
            mixed_signal_index=0,
            mixed_signal_label="No Data Yet",
            mixed_components={},
            consistency_score=0,
            initiation_counts={"her": 0, "me": 0, "mutual": 0},
            initiation_her_pct=None,
            plan_stats=PlanStats(0, 0, 0, 0, None),
            channel_stats=[],
            in_person_vs_digital_gap=None,
            one_on_one_vs_group_gap=None,
            reply_delay_stats=[],
            trend_slope_per_week=None,
            trend_label="No Data",
            recent_vs_earlier=None,
            tag_summary=TagSummary(0, 0, 0, [], [], []),
            bias_check=BiasCheck(None, None, None, 0, "Log interactions to enable self-bias tracking."),
            timeline_points=[],
            insights=[
                Insight(
                    "info",
                    "Start your interaction journal",
                    "Log at least 4–6 interactions (both warm and confusing moments) to uncover real patterns instead of single-day noise.",
                )
            ],
            bottom_line_headline="No interactions logged yet",
            bottom_line_summary=f"Add your first few interactions with {person.name} to track warmth, volatility, follow-through, and channel gaps.",
            suggested_next_step="Click '+ Log Interaction' (Ctrl+N) to record a recent hangout, text exchange, or plan.",
        )

    dts = [dt for dt, _ in parsed]
    items = [it for _, it in parsed]
    warmths = [it.warmth for it in items]
    clarities = [it.clarity for it in items]

    span_days = max(0.0, (dts[-1] - dts[0]).total_seconds() / 86400.0)
    avg_warmth = statistics.mean(warmths)
    avg_clarity = statistics.mean(clarities)
    warmth_std = statistics.pstdev(warmths) if n >= 2 else 0.0

    # Recency-weighted warmth (21-day half-life anchored at latest logged event)
    latest_dt = dts[-1]
    weights = [
        math.exp(-math.log(2) * max(0.0, (latest_dt - dt).total_seconds() / 86400.0) / 21.0)
        for dt in dts
    ]
    weighted_warmth = sum(w * val for w, val in zip(weights, warmths)) / sum(weights)

    # Timeline + Whiplash & reversals
    step_deltas: list[int] = []
    reversal_count = 0
    timeline_points: list[TimelinePoint] = []
    for idx, (dt, it) in enumerate(parsed):
        window_start = max(0, idx - 2)
        rolling = statistics.mean(warmths[window_start : idx + 1])
        if idx == 0:
            delta = 0
            is_whip = False
        else:
            prev_w = warmths[idx - 1]
            delta = it.warmth - prev_w
            step_deltas.append(abs(delta))
            is_whip = abs(delta) >= 2
            if (prev_w >= 4 and it.warmth <= 2) or (prev_w <= 2 and it.warmth >= 4):
                reversal_count += 1
        timeline_points.append(
            TimelinePoint(
                interaction=it,
                dt=dt,
                rolling_warmth=rolling,
                step_delta=delta,
                is_whiplash=is_whip,
            )
        )

    avg_step_swing = statistics.mean(step_deltas) if step_deltas else 0.0
    max_step_swing = max(step_deltas) if step_deltas else 0
    reversal_rate = (reversal_count / (n - 1)) if n >= 2 else 0.0

    # Initiation counts
    init_counts = {"her": 0, "me": 0, "mutual": 0}
    for it in items:
        key = it.initiator if it.initiator in init_counts else "mutual"
        init_counts[key] += 1
    direct_inits = init_counts["her"] + init_counts["me"]
    initiation_her_pct = (100.0 * init_counts["her"] / direct_inits) if direct_inits > 0 else None

    # Plan follow-through
    plan_pos = sum(1 for it in items if it.plan_outcome in POSITIVE_PLAN_OUTCOMES)
    plan_neg = sum(1 for it in items if it.plan_outcome in NEGATIVE_PLAN_OUTCOMES)
    plan_declined = sum(1 for it in items if it.plan_outcome == "declined_clear")
    plan_total = plan_pos + plan_neg + plan_declined
    accountable_plans = plan_pos + plan_neg
    follow_through_rate = (100.0 * plan_pos / accountable_plans) if accountable_plans > 0 else None
    plan_stats = PlanStats(
        total=plan_total,
        positive=plan_pos,
        negative=plan_neg,
        declined_clear=plan_declined,
        follow_through_rate=follow_through_rate,
    )

    # Channel breakdown
    by_channel: dict[str, list[Interaction]] = defaultdict(list)
    for it in items:
        by_channel[it.channel].append(it)
    channel_stats: list[ChannelStat] = []
    for ch, ch_items in by_channel.items():
        ws = [x.warmth for x in ch_items]
        cs = [x.clarity for x in ch_items]
        channel_stats.append(
            ChannelStat(
                channel=ch,
                label=CHANNEL_LABELS.get(ch, ch),
                count=len(ch_items),
                avg_warmth=statistics.mean(ws),
                avg_clarity=statistics.mean(cs),
                warmth_std=statistics.pstdev(ws) if len(ws) >= 2 else 0.0,
            )
        )
    channel_stats.sort(key=lambda s: (-s.count, -s.avg_warmth))

    # In-person vs Digital gap
    in_person_ws = [it.warmth for it in items if it.channel in IN_PERSON_CHANNELS]
    digital_ws = [it.warmth for it in items if it.channel in DIGITAL_CHANNELS]
    in_person_vs_digital_gap: Optional[tuple[float, float, float]] = None
    if in_person_ws and digital_ws:
        ip_avg = statistics.mean(in_person_ws)
        dg_avg = statistics.mean(digital_ws)
        in_person_vs_digital_gap = (ip_avg, dg_avg, ip_avg - dg_avg)

    # 1-on-1 vs Group gap
    one_ws = [it.warmth for it in items if it.channel == "in_person_1on1"]
    grp_ws = [it.warmth for it in items if it.channel == "in_person_group"]
    one_on_one_vs_group_gap: Optional[tuple[float, float, float]] = None
    if one_ws and grp_ws:
        o_avg = statistics.mean(one_ws)
        g_avg = statistics.mean(grp_ws)
        one_on_one_vs_group_gap = (o_avg, g_avg, o_avg - g_avg)

    # Reply delay stats (excluding N/A)
    by_delay: dict[str, list[Interaction]] = defaultdict(list)
    for it in items:
        if it.reply_delay and it.reply_delay != "na":
            by_delay[it.reply_delay].append(it)
    reply_delay_stats = [
        ReplyDelayStat(
            delay=d,
            label=REPLY_DELAY_LABELS.get(d, d),
            count=len(d_items),
            avg_warmth=statistics.mean(x.warmth for x in d_items),
        )
        for d, d_items in sorted(by_delay.items(), key=lambda kv: REPLY_DELAY_ORDER.get(kv[0], 99))
    ]

    # Trend / trajectory
    trend_slope_per_week: Optional[float] = None
    trend_label = "Early Data"
    recent_vs_earlier: Optional[tuple[float, float]] = None
    if n >= 4:
        split = max(2, n // 2)
        earlier_avg = statistics.mean(warmths[:split])
        recent_avg = statistics.mean(warmths[split:])
        recent_vs_earlier = (recent_avg, earlier_avg)
        if span_days >= 3.0:
            weeks = [(dt - dts[0]).total_seconds() / (86400.0 * 7.0) for dt in dts]
            trend_slope_per_week = _linear_slope(weeks, [float(w) for w in warmths])
        else:
            # All logged within a couple days; compute slope over interaction index
            trend_slope_per_week = _linear_slope([float(i) for i in range(n)], [float(w) for w in warmths])

        delta_recent = recent_avg - earlier_avg
        slope_val = trend_slope_per_week or 0.0
        if delta_recent >= 0.45 or slope_val >= 0.25:
            trend_label = "Heating Up"
        elif delta_recent <= -0.45 or slope_val <= -0.25:
            trend_label = "Cooling Down"
        else:
            trend_label = "Steady"
    elif n >= 2:
        trend_label = "Early Data"

    # Tag breakdown
    warm_counter: Counter[str] = Counter()
    mixed_counter: Counter[str] = Counter()
    cooling_counter: Counter[str] = Counter()
    for it in items:
        for tag in it.tags:
            cat = TAG_CATEGORY_LOOKUP.get(tag, "mixed")
            if cat == "warm":
                warm_counter[tag] += 1
            elif cat == "cooling":
                cooling_counter[tag] += 1
            else:
                mixed_counter[tag] += 1

    warm_tag_total = sum(warm_counter.values())
    mixed_tag_total = sum(mixed_counter.values())
    cooling_tag_total = sum(cooling_counter.values())
    tag_summary = TagSummary(
        warm_count=warm_tag_total,
        mixed_count=mixed_tag_total,
        cooling_count=cooling_tag_total,
        top_warm=warm_counter.most_common(5),
        top_mixed=mixed_counter.most_common(5),
        top_cooling=cooling_counter.most_common(5),
    )

    # Self-bias check
    calm_ws = [it.warmth for it in items if it.user_state == "calm"]
    neutral_ws = [it.warmth for it in items if it.user_state == "neutral"]
    anxious_ws = [it.warmth for it in items if it.user_state == "anxious"]
    calm_avg = statistics.mean(calm_ws) if calm_ws else None
    neutral_avg = statistics.mean(neutral_ws) if neutral_ws else None
    anxious_avg = statistics.mean(anxious_ws) if anxious_ws else None

    if len(anxious_ws) >= 2 and (calm_avg is not None or neutral_avg is not None):
        baseline_avg = calm_avg if calm_avg is not None else neutral_avg
        assert baseline_avg is not None
        assert anxious_avg is not None
        diff = baseline_avg - anxious_avg
        if diff >= 1.1:
            bias_note = (
                f"When logging while anxious/overthinking (n={len(anxious_ws)}), warmth averaged "
                f"{anxious_avg:.1f}/5 vs {baseline_avg:.1f}/5 when grounded. Either cold moments trigger "
                "anxiety, or anxious days make lukewarm moments feel colder — revisit notes calmly before reacting."
            )
        elif diff <= -0.5:
            bias_note = "Your anxious check-ins didn't score lower than calm ones — your read looks fairly objective."
        else:
            bias_note = "No strong mood skew detected between your grounded and anxious logs."
    else:
        bias_note = "Track your headspace (Calm / Neutral / Anxious) across a few entries to check for overthinking bias."

    bias_check = BiasCheck(
        calm_avg=calm_avg,
        neutral_avg=neutral_avg,
        anxious_avg=anxious_avg,
        anxious_count=len(anxious_ws),
        note=bias_note,
    )

    # ── Composite Scores ─────────────────────────────────────────────────

    # 1. Mixed Signal Index (0..100) with transparent weighted components
    weighted_parts: list[tuple[str, float, float]] = []  # (name, raw_0_1, weight)

    if n >= 2:
        swing_norm = _clamp(avg_step_swing / 2.2)
        rev_norm = _clamp(reversal_rate / 0.45)
        volatility_comp = 0.6 * swing_norm + 0.4 * rev_norm
        weighted_parts.append(("Warmth Whiplash", volatility_comp, 0.35))

    ambiguity_comp = _clamp((5.0 - avg_clarity) / 4.0)
    weighted_parts.append(("Low Clarity", ambiguity_comp, 0.25))

    if in_person_vs_digital_gap is not None:
        gap_comp = _clamp(abs(in_person_vs_digital_gap[2]) / 2.0)
        weighted_parts.append(("In-Person vs Text Gap", gap_comp, 0.15))

    # Words vs actions mismatch
    action_mismatch_signals: list[float] = []
    if follow_through_rate is not None:
        ft_frac = follow_through_rate / 100.0
        warmth_expectation = _clamp((avg_warmth - 2.0) / 2.5)
        # Warm moments paired with flaky follow-through is textbook mixed signals
        action_mismatch_signals.append(_clamp((1.0 - ft_frac) * (0.4 + 0.6 * warmth_expectation)))
    if initiation_her_pct is not None and direct_inits >= 3 and avg_warmth >= 3.3:
        one_sided = _clamp((40.0 - initiation_her_pct) / 40.0)
        action_mismatch_signals.append(one_sided * 0.85)
    if action_mismatch_signals:
        weighted_parts.append(("Words vs Actions", max(action_mismatch_signals), 0.15))

    total_tags = warm_tag_total + mixed_tag_total + cooling_tag_total
    if total_tags > 0:
        w_share = warm_tag_total / total_tags
        m_share = mixed_tag_total / total_tags
        c_share = cooling_tag_total / total_tags
        polarity_conflict = _clamp(2.0 * min(w_share, c_share) + 1.15 * m_share)
        weighted_parts.append(("Conflicting Signal Tags", polarity_conflict, 0.10))

    total_weight = sum(wt for _, _, wt in weighted_parts) or 1.0
    raw_mixed = sum(val * wt for _, val, wt in weighted_parts) / total_weight
    mixed_signal_index = int(round(_clamp(raw_mixed) * 100))
    mixed_components = {
        name: int(round(_clamp(val) * 100)) for name, val, _ in weighted_parts
    }

    if mixed_signal_index >= 70:
        mixed_label = "Very High • Heavy Hot & Cold"
    elif mixed_signal_index >= 50:
        mixed_label = "High • Clearly Mixed"
    elif mixed_signal_index >= 30:
        mixed_label = "Moderate • Some Ambiguity"
    else:
        if avg_warmth >= 3.6:
            mixed_label = "Low • Consistently Warm"
        elif avg_warmth <= 2.4:
            mixed_label = "Low • Consistently Distant"
        else:
            mixed_label = "Low • Steady / Predictable"

    # 2. Consistency Score (0..100)
    consistency_parts: list[tuple[float, float]] = []
    stability = _clamp(1.0 - (warmth_std / 1.7))
    consistency_parts.append((stability, 0.40))
    consistency_parts.append((_clamp((avg_clarity - 1.0) / 4.0), 0.25))
    if follow_through_rate is not None:
        consistency_parts.append((follow_through_rate / 100.0, 0.35))
    elif n >= 2:
        step_stab = _clamp(1.0 - avg_step_swing / 2.5)
        consistency_parts.append((step_stab, 0.35))
    c_wt = sum(wt for _, wt in consistency_parts) or 1.0
    consistency_score = int(round(_clamp(sum(v * wt for v, wt in consistency_parts) / c_wt) * 100))

    # 3. Overall Interest / Warmth Signal Score (0..100)
    base_interest = _clamp((weighted_warmth - 1.0) / 4.0)
    interest_parts: list[tuple[float, float]] = [(base_interest, 0.60)]
    if follow_through_rate is not None:
        interest_parts.append((follow_through_rate / 100.0, 0.20))
    if initiation_her_pct is not None and direct_inits >= 2:
        # 50%+ initiation from her is full reciprocity signal
        recip = _clamp(initiation_her_pct / 55.0)
        interest_parts.append((recip, 0.12))
    if total_tags > 0:
        tag_valence = _clamp((warm_tag_total + 0.35 * mixed_tag_total) / total_tags)
        interest_parts.append((tag_valence, 0.08))
    i_wt = sum(wt for _, wt in interest_parts) or 1.0
    interest_score = int(round(_clamp(sum(v * wt for v, wt in interest_parts) / i_wt) * 100))

    # ── Pattern Insights ─────────────────────────────────────────────────
    insights: list[Insight] = []

    if n < 4:
        insights.append(
            Insight(
                "info",
                f"Early sample size ({n} interaction{'s' if n != 1 else ''})",
                "Patterns stabilize around 5–8 logged interactions. Treat current scores as a rough early read.",
            )
        )

    # Whiplash insight
    if n >= 3 and (reversal_count >= 2 or avg_step_swing >= 1.5):
        insights.append(
            Insight(
                "caution",
                f"Strong hot-and-cold swings ({reversal_count} reversals)",
                f"Warmth shifts by an average of {avg_step_swing:.1f} points between consecutive interactions "
                f"(max swing: {max_step_swing}). That whiplash is the #1 driver of feeling confused.",
            )
        )
    elif n >= 4 and warmth_std <= 0.65:
        insights.append(
            Insight(
                "positive" if avg_warmth >= 3.5 else "info",
                "Very steady emotional temperature",
                f"Warmth stays tightly clustered around {avg_warmth:.1f}/5 (std dev {warmth_std:.2f}). "
                "Her behavior is consistent rather than hot-and-cold.",
            )
        )

    # Channel gap insight
    if in_person_vs_digital_gap is not None:
        ip_avg, dg_avg, diff = in_person_vs_digital_gap
        if diff >= 1.1:
            insights.append(
                Insight(
                    "mixed",
                    f"Much warmer in person ({ip_avg:.1f}) than over text ({dg_avg:.1f})",
                    "Classic channel mismatch: she engages well face-to-face but comes off dry or distant digitally. "
                    "Don't over-analyze texts — judge mostly by whether she actually says yes to seeing you in person.",
                )
            )
        elif diff <= -1.1:
            insights.append(
                Insight(
                    "caution",
                    f"Warmer over text ({dg_avg:.1f}) than in person ({ip_avg:.1f})",
                    "Digital flirting without matching in-person warmth often signals validation/boredom texting rather than real-life romantic follow-through.",
                )
            )

    # 1-on-1 vs Group dynamic
    if one_on_one_vs_group_gap is not None:
        o_avg, g_avg, diff = one_on_one_vs_group_gap
        if diff >= 1.0:
            insights.append(
                Insight(
                    "positive",
                    f"Warmer 1-on-1 ({o_avg:.1f}) than in groups ({g_avg:.1f})",
                    "She opens up more when it's just the two of you — guardedness in groups is common and not necessarily disinterest.",
                )
            )
        elif diff <= -1.0:
            insights.append(
                Insight(
                    "mixed",
                    f"Warmer in groups ({g_avg:.1f}) than 1-on-1 ({o_avg:.1f})",
                    "Higher energy in group settings than solo can point toward social friendliness rather than romantic intent.",
                )
            )

    # Words vs actions / plans
    if follow_through_rate is not None:
        if follow_through_rate < 50.0 and avg_warmth >= 3.0:
            insights.append(
                Insight(
                    "caution",
                    f"Low plan follow-through ({follow_through_rate:.0f}%) despite warm moments",
                    f"Only {plan_pos} of {accountable_plans} plans were kept/accepted/rescheduled clearly, while {plan_neg} "
                    "were vague or cancelled. Actions carry more truth than momentary flirting.",
                )
            )
        elif follow_through_rate >= 75.0 and accountable_plans >= 2:
            insights.append(
                Insight(
                    "positive",
                    f"Strong plan follow-through ({follow_through_rate:.0f}%)",
                    f"{plan_pos} of {accountable_plans} plans materialized or were clearly rescheduled with a new time — strong behavioral consistency.",
                )
            )

    # Initiation balance
    if initiation_her_pct is not None and direct_inits >= 3:
        if initiation_her_pct <= 22.0:
            insights.append(
                Insight(
                    "caution",
                    f"Mostly one-sided initiation (you: {100 - initiation_her_pct:.0f}%, her: {initiation_her_pct:.0f}%)",
                    "You are starting almost all direct contact. Try pausing initiation briefly to see if she naturally steps in.",
                )
            )
        elif initiation_her_pct >= 40.0:
            insights.append(
                Insight(
                    "positive",
                    f"Healthy two-way initiation (her: {initiation_her_pct:.0f}%)",
                    "She regularly reaches out on her own — a strong baseline indicator of genuine interest.",
                )
            )

    # Slow replies but warm content check
    slow_items = [it for it in items if it.reply_delay in {"slow", "very_slow"}]
    if len(slow_items) >= 2:
        slow_warmth = statistics.mean(it.warmth for it in slow_items)
        if slow_warmth >= 3.8:
            insights.append(
                Insight(
                    "info",
                    "Slow replies, but high warmth when she does reply",
                    f"Her slow replies still average {slow_warmth:.1f}/5 warmth — she may genuinely just be a busy or bad texter rather than cold.",
                )
            )
        elif slow_warmth <= 2.3:
            insights.append(
                Insight(
                    "caution",
                    "Slow AND low-effort replies",
                    f"Delayed replies average only {slow_warmth:.1f}/5 warmth, suggesting low digital priority.",
                )
            )

    # Trajectory insight
    if recent_vs_earlier is not None and n >= 5:
        rec, ear = recent_vs_earlier
        if trend_label == "Heating Up":
            insights.append(
                Insight(
                    "positive",
                    f"Momentum is heating up ({ear:.1f} → {rec:.1f})",
                    "Recent interactions are noticeably warmer than earlier ones.",
                )
            )
        elif trend_label == "Cooling Down":
            insights.append(
                Insight(
                    "caution",
                    f"Momentum is cooling down ({ear:.1f} → {rec:.1f})",
                    "Recent interactions are colder than your earlier baseline — watch for a slow fade.",
                )
            )

    # Bias insight if notable
    if (
        len(anxious_ws) >= 2
        and calm_avg is not None
        and anxious_avg is not None
        and (calm_avg - anxious_avg) >= 1.1
    ):
        insights.append(
            Insight(
                "info",
                "Headspace check: anxious days score noticeably colder",
                bias_note,
            )
        )

    # ── Grounded Bottom-Line Synthesis ───────────────────────────────────
    headline, summary, next_step = _synthesize_bottom_line(
        person=person,
        n=n,
        avg_warmth=avg_warmth,
        weighted_warmth=weighted_warmth,
        mixed_index=mixed_signal_index,
        consistency=consistency_score,
        follow_through=follow_through_rate,
        her_init_pct=initiation_her_pct,
        in_person_gap=in_person_vs_digital_gap,
        trend_label=trend_label,
    )

    return AnalysisReport(
        person=person,
        total_count=n,
        date_span_days=span_days,
        avg_warmth=avg_warmth,
        weighted_warmth=weighted_warmth,
        interest_score=interest_score,
        avg_clarity=avg_clarity,
        warmth_std=warmth_std,
        avg_step_swing=avg_step_swing,
        max_step_swing=max_step_swing,
        reversal_count=reversal_count,
        reversal_rate=reversal_rate,
        mixed_signal_index=mixed_signal_index,
        mixed_signal_label=mixed_label,
        mixed_components=mixed_components,
        consistency_score=consistency_score,
        initiation_counts=init_counts,
        initiation_her_pct=initiation_her_pct,
        plan_stats=plan_stats,
        channel_stats=channel_stats,
        in_person_vs_digital_gap=in_person_vs_digital_gap,
        one_on_one_vs_group_gap=one_on_one_vs_group_gap,
        reply_delay_stats=reply_delay_stats,
        trend_slope_per_week=trend_slope_per_week,
        trend_label=trend_label,
        recent_vs_earlier=recent_vs_earlier,
        tag_summary=tag_summary,
        bias_check=bias_check,
        timeline_points=timeline_points,
        insights=insights,
        bottom_line_headline=headline,
        bottom_line_summary=summary,
        suggested_next_step=next_step,
    )


def _synthesize_bottom_line(
    person: Person,
    n: int,
    avg_warmth: float,
    weighted_warmth: float,
    mixed_index: int,
    consistency: int,
    follow_through: Optional[float],
    her_init_pct: Optional[float],
    in_person_gap: Optional[tuple[float, float, float]],
    trend_label: str,
) -> tuple[str, str, str]:
    if n < 3:
        return (
            "Too early for a verdict",
            f"You have {n} logged interaction{'s' if n != 1 else ''} with {person.name} "
            f"(avg warmth {avg_warmth:.1f}/5). Log a few more moments across both casual chats and concrete plans before drawing conclusions.",
            "Keep logging objectively right after interactions (both good and frustrating ones) to avoid hindsight bias.",
        )

    # Clear positive
    if mixed_index < 35 and weighted_warmth >= 3.7 and (follow_through is None or follow_through >= 65):
        return (
            "Strong & consistent green lights",
            f"Her behavior isn't really mixed — warmth averages {avg_warmth:.1f}/5 with high consistency ({consistency}/100) "
            f"and a low mixed-signal index ({mixed_index}/100).",
            "Stop second-guessing and lean in: suggest a clear, fun 1-on-1 plan or express your interest directly.",
        )

    # Clear low interest (not mixed)
    if mixed_index < 35 and weighted_warmth <= 2.4:
        return (
            "Consistently low romantic signal (not actually mixed)",
            f"Warmth stays low ({avg_warmth:.1f}/5) without big warm spikes ({mixed_index}/100 mixed index). "
            "That usually reads as polite distance or low availability rather than mind games.",
            "Pull back your investment and match her energy. Don't chase clarity that her consistency is already giving you.",
        )

    # Classic hot-and-cold with low follow-through
    if mixed_index >= 55 and follow_through is not None and follow_through < 50:
        extra = ""
        if in_person_gap and in_person_gap[2] >= 1.0:
            extra = f" In-person moments are warm ({in_person_gap[0]:.1f}/5), which keeps hope alive, while texting ({in_person_gap[1]:.1f}/5) and plans stall."
        return (
            "High warmth spikes, low behavioral follow-through",
            f"Mixed Signal Index is {mixed_index}/100 with only {follow_through:.0f}% plan follow-through.{extra} "
            "When chemistry feels great in the moment but concrete plans keep slipping, it often means she enjoys your company/attention without prioritizing moving things forward.",
            "Test for clarity once: propose one specific, low-pressure 1-on-1 plan (day + time). If it's vague or cancelled without her offering a concrete alternative, take that as your answer.",
        )

    # Channel mismatch (great in person, bad texter)
    if in_person_gap and in_person_gap[2] >= 1.1 and (follow_through is None or follow_through >= 55):
        return (
            "Likely a channel gap (warm in person, dry over text)",
            f"In-person warmth ({in_person_gap[0]:.1f}/5) is substantially higher than digital warmth ({in_person_gap[1]:.1f}/5). "
            "What feels like 'mixed signals' may largely be a mismatched texting style.",
            "Use texting mainly to set up in-person time rather than gauging emotional temperature through reply speed.",
        )

    # Heavy hot-and-cold without plan data yet
    if mixed_index >= 55:
        return (
            "Genuine hot-and-cold volatility",
            f"Her warmth swings noticeably (Mixed Signal Index {mixed_index}/100, consistency {consistency}/100, trend: {trend_label}). "
            "It makes complete sense that you feel unsure where you stand.",
            "Move out of ambiguity: stop trying to decode passive cues and anchor on concrete actions (initiating + keeping 1-on-1 plans) — or simply ask her out directly.",
        )

    # Moderate ambiguity / friendly zone
    init_clause = ""
    if her_init_pct is not None and her_init_pct <= 25:
        init_clause = f" You're also doing most of the initiating ({100 - her_init_pct:.0f}%)."
    return (
        "Moderate ambiguity — friendly or undecided",
        f"Signals hover around {avg_warmth:.1f}/5 warmth with moderate ambiguity ({mixed_index}/100 mixed index, trend: {trend_label}).{init_clause} "
        "Could be cautious interest, busy life, or strictly friendly warmth.",
        "Raise clarity instead of collecting more guesses: make a slightly more direct 1-on-1 invite or playful flirt and watch how clearly she responds.",
    )
