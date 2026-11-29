# Safety and validation boundary

**Research/demo only. Not certified, approved or validated for railway operations.**

This application must never control trains, signals, interlocking, points, brakes, throttle, movement authority or any railway asset. It provides no control endpoint, actuator interface or live railway connection. Outputs are advisory synthetic examples only and must not replace qualified human judgement.

The risk score is a heuristic indicator, not a probability of accident or failure. The model and all reported metrics use a synthetic generator, not real railway records. The corridor simulator is a toy model that omits signalling, interlocking, block occupancy, platform capacity, route conflicts, crew/rolling-stock constraints and dispatch procedures. Sensor examples are simulated browser inputs. Drift experiments assume immediate synthetic residuals; real target labels may be delayed, missing or revised.

Any future work with real data would require data rights, cyber-security review, domain-expert validation, temporally correct evaluation, independent safety assessment, human-factors study, formal assurance, regulatory approval and a fully separate operational integration process. This repository does not claim to meet those requirements.
