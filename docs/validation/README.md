# Validation: simulated accuracy and latency

> **Everything here is synthetic or measured on one laptop over loopback.** It shows how the shipped code behaves on a controlled model. It is not evidence of real-world accuracy, of cellular performance, or of any safety benefit.

Reproduce (from `backend/`):

```
python -m validation.monte_carlo --n 6000      # writes docs/validation/accuracy.json
python -m validation.latency_stress            # writes docs/validation/latency.json
python -m validation.charts                    # writes docs/validation/*.png
```

## Predictor accuracy (6,000 randomised encounters, seed 360)

Motorcycle at 30-80 km/h, first seen 70 m out; 10 frames/s; 0.25 m position noise; 5% missed detections.

| Encounter | Count | Amber shown | "conflict" state |
|---|---|---|---|
| Car turns across within 1 s of the motorcycle (**true conflict**) | 1,500 | **1,500 (100%)**, 0 missed | n/a |
| Car turns and clears 3-6 s early | 1,500 | 448 (30%), early caution by design | 0% |
| Car waits in the turn pocket | 1,500 | 1,500 (100%), caution by design | 73% while it is still rolling in |
| Car drives straight on in the other lane | 1,500 | **0 (0%)** | 0% |

Warning lead time before the motorcycle reaches the conflict zone, true conflicts: median **3.2 s**, 5th percentile 2.1 s, 95th 4.8 s. At least 1.5 s of warning in 99.5% of true conflicts; at least 2.0 s in 96.5%.

Decision compute time: median 0.18 ms, 99th percentile 0.40 ms (297,139 decisions).

### What the evaluation changed in the code

- Before the fix, **16.5% of straight-through cars** in the other lane raised a false `conflict`, because velocity noise pointed their 5-second forecast at the conflict zone. The predictor now only counts a vehicle's arrival if its path goes through the turning zone first. Result: 0 of 1,500.
- A stationary car was treated as moving (speed threshold 0.1 m/s, below the noise floor). Threshold is now 1.0 m/s.
- `main._observations_to_snapshots` only ever returned the **last** track (an indentation bug), so the live pipeline could never see a motorcycle and a car together. Fixed, and velocity is now a least-squares fit over recent observations instead of a two-point difference.

## Latency

### Measured (loopback, real FastAPI + SQLite + HTTP)

| Test | p50 | p99 | Notes |
|---|---|---|---|
| `POST /warning/deliver`, 1 sender | 11.7 ms | 15.7 ms | |
| 16 concurrent senders | 5.3 ms | 534 ms | 266 warnings/s, 0 errors |
| 64 concurrent senders | 31.9 ms | 1,974 ms | 203 warnings/s, 0 errors |
| Trigger to display ACK, 500 ms poll (as shipped) | 348 ms | 503 ms | polling dominates |
| Trigger to display ACK, 100 ms poll | 72 ms | 127 ms | |

Before enabling SQLite write-ahead logging: 16 senders p99 3,371 ms; 64 senders p99 6,232 ms with 27 failed requests. One junction produces at most about 10 decisions a second, so the tail matters for multi-junction scale, not the demo.

### Modelled: camera to helmet HUD

No radio hardware exists yet. Hop assumptions are listed in `latency.json` and must be replaced by field measurements.

| Hop | Mean | Basis |
|---|---|---|
| Frame wait + detection/tracking | 79 ms | 10 fps camera; 29 ms measured vision latency |
| Decision + warning store | 12.5 ms | measured |
| Cellular, backend to phone | 38 ms | **assumed** median 30 ms, p99 150 ms |
| Phone relay | 15 ms | **assumed** |
| Bluetooth LE notify | 20 ms | **assumed** 30 ms connection interval |
| HUD light, tone, display | 7 ms | **assumed** |
| **Total** | **median 169 ms, p99 299 ms** | 200,000 samples |

With a median 3.2 s of simulated lead time and 0.3 s worst-case modelled delay, about 2.9 s remains for the rider to react. Whether that is enough on a real road is untested.

## Limits

- The encounter model is a simple T-junction with straight-line motion; real turning paths curve and real riders brake.
- Detection noise is Gaussian and independent; real detector errors are correlated and worse at night and in rain.
- One motorcycle and one car per encounter.
- No cellular, Bluetooth or helmet hardware was measured.
