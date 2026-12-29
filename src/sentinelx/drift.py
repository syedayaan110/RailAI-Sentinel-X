"""Warm-up baseline plus one-sided cumulative mean-shift monitor and demo stream."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random


@dataclass(slots=True)
class DriftMonitor:
    delta: float = 0.15
    threshold: float = 8.0
    warmup_samples: int = 20
    mean: float = 0.0
    count: int = 0
    cumulative: float = 0.0
    _baseline_sum: float = 0.0
    _baseline_ready: bool = False

    def update(self, value: float) -> bool:
        self.count += 1
        if not self._baseline_ready:
            self._baseline_sum += value
            self.mean = self._baseline_sum / self.count
            if self.count >= self.warmup_samples:
                self._baseline_ready = True
            return False
        # One-sided Page-Hinkley/CUSUM-style statistic against the frozen warm-up mean.
        self.cumulative = max(0.0, self.cumulative + value - self.mean - self.delta)
        return self.cumulative > self.threshold


def run_drift_experiment(
    seed: int = 9, length: int = 500, shift_at: int = 260
) -> dict[str, object]:
    if not 20 <= shift_at < length:
        raise ValueError("shift_at must be between 20 and length - 1")
    rng = Random(seed)
    monitor = DriftMonitor(delta=0.20, threshold=12.0, warmup_samples=40)
    detections = []
    stream = []
    for i in range(length):
        value = rng.gauss(0, 1) + (2.2 if i >= shift_at else 0)
        detected = monitor.update(value)
        stream.append(round(value, 3))
        if detected and not detections:
            detections.append(i)
    return {
        "seed": seed,
        "length": length,
        "injected_shift_at": shift_at,
        "detected_at": detections[0] if detections else None,
        "delay_samples": detections[0] - shift_at if detections else None,
        "stream_preview": stream[:50] + stream[-50:],
        "notice": (
            "Synthetic stream with immediate labels; real railway labels are delayed and noisy."
        ),
    }
