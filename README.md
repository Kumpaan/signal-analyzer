# SignalScope — Local Mixed Signals Analyzer

A private, 100% offline Python desktop GUI app for logging real-world and text interactions and uncovering objective behavioral patterns behind mixed signals.

## Features

- **Zero External Dependencies**: Runs directly on standard Python 3 + `tkinter` + `sqlite3` (no API keys, no cloud sync, no pip installs required).
- **Focused on One Person (Plus Optional Baselines)**: Pin your primary focus (`★`) while optionally logging other people or a consistent baseline for side-by-side comparison.
- **Fast Interaction Journal (`Ctrl+N`)**:
  - Log date/time, channel (`In-Person 1-on-1`, `Group`, `Text`, `Call`, `Social Media`, `Plans`), who initiated, **Warmth (1–5)**, **Clarity (1–5)**, reply speed, plan outcomes (`Kept`, `Rescheduled with time`, `Vague`, `Cancelled`, etc.), your own headspace (`Calm / Neutral / Anxious`), quick signal tags, and notes.
- **Offline Statistical & Pattern Engine**:
  - **Interest Signal (0–100)**: Recency-weighted warmth (21-day half-life) combined with follow-through and initiation reciprocity.
  - **Mixed Signal Index (0–100)**: Transparently weighted across **Warmth Whiplash** (consecutive swings & hot↔cold reversals), **Low Clarity**, **In-Person vs. Text Gap**, **Words vs. Actions mismatch**, and **Conflicting Signal Tags**. Correctly distinguishes *consistently cold* (low mixed index) from *genuinely hot-and-cold* (high mixed index).
  - **Channel & Context Gap Detection**: Compares in-person warmth vs. digital warmth, and 1-on-1 vs. group settings.
  - **Reply Speed vs. Warmth**: Checks whether slow replies are still warm (busy/bad texter) or low-effort.
  - **Self-Bias / Overthinking Check**: Compares ratings logged while anxious vs. calm/grounded.
- **Interactive Charts**: Hover tooltips and click-to-edit directly on the Warmth & Clarity Timeline.
- **Sample Demo Mode & Export**: Load clearly labeled `[Demo]` profiles with one click to explore the charts (and remove them anytime without touching real profiles), plus JSON and CSV export.

## Running the App

```bash
python3 main.py
```

Optional flags:

```bash
# Start with sample [Demo] profiles preloaded (if DB is empty)
python3 main.py --demo

# Use a custom SQLite database path
python3 main.py --db /path/to/custom.db
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
