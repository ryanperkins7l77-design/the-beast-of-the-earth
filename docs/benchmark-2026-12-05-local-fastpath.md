# Local fast-path benchmark — 2026-12-05

Compared reproduced baseline ThreadPoolExecutor(max_workers=5) and optimized direct execution for lightweight health/sum tasks in an isolated Python environment, using the run-path structure at revision 7b8f3e4d977b78282df62f9f30ce41d7dbc03f25. The execute function was a lightweight equivalent, not the complete deployed runner. 100 alternating repetitions per workload; median wall-clock times; task results, IDs and success checked for every batch. No provider calls or costs.

| Tasks | Baseline ms | Optimized ms | Speedup |
|---:|---:|---:|---:|
|5|0.676825|0.005154|131.32x|
|25|2.117065|0.015316|138.23x|
|100|2.3732045|0.0466365|50.89x|

These are local microbenchmark results, not end-to-end AI acceleration or production measurements. Full runner, network/provider latency, throughput, and deployment require separate validation. GitHub targeted regression run 47538714117 succeeded.
