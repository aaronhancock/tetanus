# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9637× | 2.5210× | 0.9408× | 1.0168× | 1.0371× | 0.9697× | 0.3451× |
| collatz | 0.9468× | 2.5443× | 0.9307× | 1.0136× | 1.0139× | 0.9495× | 0.3451× |
| recursion | 0.8494× | 2.6705× | 0.9328× | 0.7757× | 0.7744× | 0.9495× | 0.3452× |
| sieve | 0.8322× | 2.0485× | 0.9002× | 0.9939× | 0.9967× | 0.9956× | 0.3455× |
| strings | 0.8854× | 1.5754× | 0.9067× | 0.3476× | 0.3355× | 0.9608× | 0.3817× |
| Geometric mean | 0.8940× | 2.2311× | 0.9221× | 0.7731× | 0.7709× | 0.9649× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 78.99 (71.88–201.74) | 500.70 (475.54–605.61) | 70.31 (68.12–70.74) | 177.24 (170.91–196.87) | 1.44 (1.39–1.51) | 1.47 (1.41–1.61) |
| collatz | 73.20 (71.09–87.56) | 421.72 (417.24–428.74) | 64.39 (63.39–68.61) | 163.81 (157.54–171.66) | 72.47 (71.30–74.76) | 73.46 (72.13–74.68) |
| recursion | 63.79 (62.70–65.41) | 412.89 (407.44–429.01) | 63.60 (60.83–66.54) | 169.85 (163.66–178.07) | 88.00 (86.76–90.13) | 68.26 (67.93–69.69) |
| sieve | 74.34 (71.49–101.37) | 433.48 (428.88–456.26) | 76.59 (73.11–81.04) | 156.89 (151.10–167.03) | 40.71 (39.52–42.47) | 40.47 (39.62–43.76) |
| strings | 101.09 (99.97–117.23) | 432.42 (416.36–458.32) | 137.93 (123.51–172.17) | 217.30 (202.91–246.29) | 53.98 (46.89–59.39) | 18.77 (16.62–20.83) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
