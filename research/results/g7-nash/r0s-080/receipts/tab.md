
### #430 R0s, A at main 5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b (declares 0.7.0), B from PyPI 0.7.0, Q with WSClean 3.8

| Version | Wall s, median [range] | CPU s | Memory GB | Failed |
| --- | --- | --- | --- | ---: |
| A | 900.0 [895.6-900.0] | 8974.5 [8969.8-8974.8] | 23.8 [23.6-23.8] | 0 |
| B | 1514.4 [1514.3-1516.5] | 15529.1 [15528.9-15533.5] | 28.5 [28.1-29.7] | 0 |
| Q | – | – | – | 3 |

| Ratio | Wall: median of triples [range]; ratio of medians [s6 range] | CPU | Memory | Wording |
| --- | --- | --- | --- | --- |
| A/B | 0.5935 [0.5914, 0.5943]; 0.5943 [0.5906, 0.5943] | 0.5778 [0.5776, 0.5779]; 0.5779 [0.5774, 0.5779] | 0.8258 [0.8013, 0.8496]; 0.8327 [0.7946, 0.8496] | first faster |
| A/Q | – | – | – | no claim |
| B/Q | – | – | – | no claim |

Per triple: [{"A/B": {"wall": 0.5914019679059631, "cpu": 0.5776123535813408, "mem": 0.8012811867835468}}, {"A/B": {"wall": 0.594259264150445, "cpu": 0.5779417730811583, "mem": 0.8495597304908916}}, {"A/B": {"wall": 0.5934835506142555, "cpu": 0.5777513116812051, "mem": 0.8257883672039243}}]
q38-1 image 3 unavailable
q38-2 image 3 unavailable
q38-3 image 3 unavailable

| Image pair | Result | Missed |
| --- | --- | --- |
| rWA-1/rWB-1 | pass |  |
| rWA-1/rWB-2 | pass |  |
| rWA-1/rWB-3 | pass |  |
| rWA-2/rWB-1 | pass |  |
| rWA-2/rWB-2 | pass |  |
| rWA-2/rWB-3 | pass |  |
| rWA-3/rWB-1 | pass |  |
| rWA-3/rWB-2 | pass |  |
| rWA-3/rWB-3 | pass |  |
| rWA-1/q38-1 | unavailable |  |
| rWA-1/q38-2 | unavailable |  |
| rWA-1/q38-3 | unavailable |  |
| rWA-2/q38-1 | unavailable |  |
| rWA-2/q38-2 | unavailable |  |
| rWA-2/q38-3 | unavailable |  |
| rWA-3/q38-1 | unavailable |  |
| rWA-3/q38-2 | unavailable |  |
| rWA-3/q38-3 | unavailable |  |
| rWB-1/q38-1 | unavailable |  |
| rWB-1/q38-2 | unavailable |  |
| rWB-1/q38-3 | unavailable |  |
| rWB-2/q38-1 | unavailable |  |
| rWB-2/q38-2 | unavailable |  |
| rWB-2/q38-3 | unavailable |  |
| rWB-3/q38-1 | unavailable |  |
| rWB-3/q38-2 | unavailable |  |
| rWB-3/q38-3 | unavailable |  |
| rWA-2/rWA-1 | pass |  |
| rWA-3/rWA-1 | pass |  |
| rWA-3/rWA-2 | pass |  |
| rWB-2/rWB-1 | pass |  |
| rWB-3/rWB-1 | pass |  |
| rWB-3/rWB-2 | pass |  |
| q38-2/q38-1 | unavailable |  |
| q38-3/q38-1 | unavailable |  |
| q38-3/q38-2 | unavailable |  |
