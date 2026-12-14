# Release, withdrawal and pulse checks

[Release](Release.csv) · [Withdrawal](Withdrawal.csv) · [Pulse traces](Pulse.csv) · [Pulse digests](RegressionInputs.csv)

## Release from rest

Both models use identical starting grain IDs and geometry. Vertical error uses the drag-free reference before impact. A suspended grain remained above the bed within 50 µm of its starting position. No matched compact TRACE release or withdrawal capture was available.

| Fixture | Model | Suspended at 50 ms | Eligible at 100 ms | 100 ms RMSE in mm | Mean top drop in mm¹ | Still clear in last 100 ms |
|---|---|---:|---:|---:|---:|---:|
| Cold | EXAMM12 | 0 / 352 | 264 | 0.0782 | 48.841 | 0 |
| Cold | EXAMM13 | 0 / 352 | 264 | 0.0782 | 48.841 | 0 |
| Long | EXAMM12 | 24 / 804 | 804 | 8.3612 | 14.767 | 0 |
| Long | EXAMM13 | 24 / 804 | 804 | 8.3612 | 14.767 | 0 |

¹ The top grain of each eligible five-grain stack or 22-grain column after 100 ms should fall 49.033 mm. The final column covers 900–1,000 ms.

## Stationary detached IDs

Each cell counts grains moving at most 50 µm from the start of the window and disconnected from tray and tool at every sampled support check. The final column counts those with over 5 mm clearance in the last window. Counts can include grains isolated in the seed.

| Stroke | Model | 150 ms lift | 350 ms hold | 2 s after withdrawal | Clear by 5 mm |
|---|---|---:|---:|---:|---:|
| Withdraw | EXAMM12 | 0 | 0 | 0 | 0 |
| Withdraw | EXAMM13 | 0 | 0 | 0 | 0 |
| Shake | EXAMM12 | 0 | 0 | 0 | 0 |
| Shake | EXAMM13 | 0 | 0 | 0 | 0 |

## Mirrored 9 mm lateral pulse

The primary group contains 8,413 fixed IDs with 5 mm clearance in all three models, both slat settings and all three branches through 100 ms. Positive and negative responses are measured relative to the stationary command. Both must exceed 50 µm in the requested direction to count. The signed response is half the mean positive-minus-negative displacement.

| Slats | Model | Both at 25 ms | Both at 50 ms | Both at 100 ms | Signed mean at 100 ms in mm |
|---:|---|---:|---:|---:|---:|
| 12 | TRACE | 0 | 2 | 12 | 0.05520 |
| 12 | EXAMM12 | 2 | 27 | 255 | 0.21284 |
| 12 | EXAMM13 | 1 | 45 | 564 | 0.42567 |
| 21 | TRACE | 0 | 5 | 64 | 0.10814 |
| 21 | EXAMM12 | 75 | 513 | 991 | 0.30604 |
| 21 | EXAMM13 | 136 | 926 | 2386 | 0.68880 |

A higher count indicates greater sensitivity. No independent physical target specifies the correct magnitude. The CSV separately tracks IDs screened through 200 ms when available.

The older five-model screen retained 6,780 IDs. Intersecting it with this run leaves 6,413 IDs. On that stricter screen, the 100 ms bidirectional counts with 12 and 21 slats respectively were 4 and 31 for TRACE, 109 and 530 for EXAMM12 and 279 and 1400 for EXAMM13.

All EXAMM‑12 and TRACE results use archived captures. TRACE denotes the compact SIFT implementation.
