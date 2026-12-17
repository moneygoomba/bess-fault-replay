from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from replay import Event, incidents, load_events


def event(seconds, asset, signal):
    return Event(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(seconds=seconds),
                 asset, "demo", signal)


class ReplayTests(unittest.TestCase):
    def test_fuzzy_window_has_topology_and_time_bounds(self):
        samples=[event(15,"SW-A","LINK_DOWN"), event(20,"PCS-01","HEARTBEAT_LOST"),
                 event(20,"PCS-03","HEARTBEAT_LOST"), event(76,"PCS-01","COMMS_ALARM")]
        results=list(incidents(samples,{"SW-A":["PCS-01"]}))
        self.assertEqual([r["candidate"] for r in results],["SW-A",None,None])

    def test_recovery_disqualifies_prior_trigger(self):
        samples=[event(1,"SW-A","LINK_DOWN"), event(2,"SW-A","LINK_UP"),
                 event(3,"PCS-01","COMMS_ALARM")]
        self.assertIsNone(next(incidents(samples,{"SW-A":["PCS-01"]}))["candidate"])

    def test_clock_normalization_dedup_and_order(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"input.csv"
            p.write_text("timestamp,asset,source,signal\n"
                "2026-01-01T00:00:10+00:00,PCS-A,pcs,COMMS_ALARM\n"
                "2025-12-31T16:00:12-08:00,SW-A,switch,LINK_DOWN\n"
                "2025-12-31T16:00:12-08:00,SW-A,switch,LINK_DOWN\n")
            events=load_events(p,{"pcs":0,"switch":4})
            self.assertEqual(len(events),2)
            self.assertEqual(events[0].asset,"SW-A")
            self.assertEqual((events[1].utc-events[0].utc).total_seconds(),2)

    def test_future_evidence_does_not_explain_past(self):
        samples=[event(2,"PCS-01","COMMS_ALARM"),event(3,"SW-A","LINK_DOWN")]
        self.assertIsNone(next(incidents(samples,{"SW-A":["PCS-01"]}))["candidate"])
