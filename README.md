# BESS Fault Replay

An offline incident replay for a fictional battery storage site. Reconciling switch and PCS logs is harder than sorting CSV rows: each clock can drift, repeat events, or describe different parts of the same incident.

```sh
python replay.py events.csv topology.json
python -m unittest -v
```

1. Apply declared source clock offsets, convert timestamps to UTC, then remove exact duplicates.
2. Group heartbeat and communications alarms with earlier link loss only when the asset is on that link's downstream map, the gap is at most 60 seconds, and the link has not recovered.
3. Write a JSON timeline that keeps sources and timestamps visible. Label every association as correlation, not confirmed root cause. Leave out-of-scope symptoms unexplained.

The sample models two linked symptoms and an unrelated alarm. It contains no site addresses, equipment dumps, real topology or control actions. In production, clock uncertainty, redundant links and independent evidence would need to be modeled before relying on this logic.

Example output: [sample-report.json](sample-report.json).
