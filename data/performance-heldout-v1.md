# Performance Lab controlled holdout v1

The CSV was fixed before running baseline A, baseline B or the MOTO360 predictor against it. These 30 case IDs and seeds are separate from the V01–V03 examples and the exploratory Monte Carlo cases. Keep the file fixed when developing a model. A new evaluation needs a new holdout version. The report includes the CSV's SHA-256 digest.

Cases H01–H10 use intersecting paths with physically overlapping conflict-zone occupancy. H11–H20 use a separate lane or a delayed turn. H21–H25 inject an obscured camera and H26–H30 inject dropped or expired transport with physically overlapping paths. Each model receives identical sampled observations and visibility flags.

Occlusion and position noise are controlled assumptions. Detection here is the observation generator's per-object detection rate. Delivery applies fixed transport conditions and the warning expiry rule. It does not create live warnings or record render acknowledgements. The Insights report lists separately any available connectivity measurements already recorded by the application.

From `backend/`, regenerate the frame-by-frame evidence with:

```sh
python -m validation.performance --out ../data/performance-heldout-v1-evidence.json.gz
```

The archived run used the holdout with canonical text SHA-256 `91b41262a453f44a503b01d24e78c8b40cff94a28a57d2798f141217888b93b2`. It evaluated 1,637 frames. All three models warned in 10 of 10 dangerous cases. A and B warned in 10 of 10 normal or safe cases, and C warned in 5 of 10. Mean warning lead on true conflicts was 3.75 s for A, 3.46 s for B, and 2.94 s for C. The models each abstained on 282 frames. The archive includes all cases, including the expired and dropped deliveries.
