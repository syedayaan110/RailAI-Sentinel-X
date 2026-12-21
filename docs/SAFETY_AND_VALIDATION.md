# Safety and validation boundary

**Research/demo only. Not certified, approved or validated for railway operations.**

This application must never control trains, signals, interlocking, points, brakes, throttle, movement authority or any railway asset. The passenger tracker displays independent provider reports and estimates from an archive. Check timestamps and verify information with railway staff. It has no actuator or control endpoint.

In the separate lab the risk score is a heuristic indicator, not a probability of accident or failure. The fallback lab model uses a synthetic generator. See [passenger benchmarks](BENCHMARKS.md) for the separate stop-level evaluation. The corridor simulator is a toy model that omits signalling, interlocking, block occupancy, platform capacity, route conflicts, crew/rolling-stock constraints and dispatch procedures. Sensor examples are simulated browser inputs. Drift experiments assume immediate synthetic residuals; real target labels may be delayed, missing or revised.

Any future work with real data would require data rights, cyber-security review, domain-expert validation, temporally correct evaluation, independent safety assessment, human-factors study, formal assurance, regulatory approval and a fully separate operational integration process. This repository does not claim to meet those requirements.
