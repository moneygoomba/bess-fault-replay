"""Correlate fictional commissioning events into an evidence-first timeline."""
import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass(frozen=True)
class Event:
    utc: datetime
    asset: str
    source: str
    signal: str


def load_events(path, offsets):
    """Offsets are seconds by which the source clock is ahead of UTC."""
    seen, events = set(), []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not {"timestamp", "asset", "source", "signal"} <= set(reader.fieldnames or ()):
            raise ValueError("Missing required event column")
        for r in reader:
            source = r["source"]
            if source not in offsets:
                raise ValueError(f"No clock offset declared for {source}")
            t = datetime.fromisoformat(r["timestamp"])
            if t.tzinfo is None:
                raise ValueError("Timestamp must contain a UTC offset")
            t = t.astimezone(timezone.utc) - timedelta(seconds=offsets[source])
            e = Event(t, r["asset"], source, r["signal"])
            if e not in seen:
                seen.add(e)
                events.append(e)
    return sorted(events, key=lambda e: (e.utc, e.asset, e.source, e.signal))


def incidents(events, topology):
    """Only group confirmed upstream link loss with descendant symptoms."""
    link_losses = [e for e in events if e.signal == "LINK_DOWN"]
    observed = {"HEARTBEAT_LOST", "COMMS_ALARM"}
    for e in events:
        if e.signal not in observed:
            continue
        eligible = []
        for trigger in link_losses:
            dt = (e.utc - trigger.utc).total_seconds()
            if e.asset in topology.get(trigger.asset, ()) and 0 <= dt <= 60:
                recovery = any(x.asset == trigger.asset and x.signal == "LINK_UP"
                               and trigger.utc <= x.utc <= e.utc for x in events)
                if not recovery:
                    eligible.append(trigger)
        trigger = max(eligible, key=lambda a: a.utc, default=None)
        yield {
            "asset": e.asset, "symptom": e.signal, "source": e.source,
            "at": e.utc.isoformat(),
            "candidate": trigger.asset if trigger else None,
            "candidate_at": trigger.utc.isoformat() if trigger else None,
            "candidate_source": trigger.source if trigger else None,
            "status": "correlated, not proven" if trigger else "unexplained",
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("events")
    p.add_argument("config")
    p.add_argument("--output", default="report.json")
    args = p.parse_args()
    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
        events = load_events(args.events, config["clock_offsets_seconds"])
        report = {"events": [{**asdict(e), "utc": e.utc.isoformat()} for e in events],
                  "incidents": list(incidents(events, config["downstream_assets"]))}
        Path(args.output).write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    except (OSError, KeyError, ValueError, TypeError) as e:
        p.error(str(e))
    for h in report["incidents"]:
        print(f"{h['at']} {h['asset']} {h['symptom']}: {h['candidate'] or '-'} ({h['status']})")


if __name__ == "__main__":
    main()
