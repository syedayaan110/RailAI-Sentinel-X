# Roadmap

The current baseline is a V6.3 compact browser UI on top of the V6.2 FastAPI and data-training implementation. The next steps are engineering tasks, not claims that the current prototype already has these capabilities.

1. Replace synthetic default inputs with licensed, documented observations and a strict provenance/data-quality contract.
2. Complete and review a real private-data training run; verify archive schema, label meaning and row accounting before publishing any derived artifact.
3. Establish chronological and route-held-out evaluation with leakage checks and calibration monitoring.
4. Add uncertainty, calibration and OOD evaluation by weather, route, train type and operating regime.
5. Build a dedicated, labelled railway-vision dataset before attempting rail-specific detection. General COCO object detection is not a track-hazard detector.
6. Validate corridor constraints with railway domain experts before making any operational claim.
7. Complete security, privacy, human-factors and independent safety assurance before considering any field-facing pilot.
