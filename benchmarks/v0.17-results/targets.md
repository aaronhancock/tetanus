# Performance targets

- Fresh / 0.6 mean 0.9116× exceeds 0.90×

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9392× | 2.4937× | 0.9438× | 1.0734× | 1.0642× | 0.9700× | 0.3451× |
| collatz | 0.9250× | 2.4568× | 0.9405× | 1.0172× | 1.0169× | 0.9400× | 0.3451× |
| recursion | 0.9209× | 2.5524× | 0.9401× | 0.7829× | 0.7806× | 0.9400× | 0.3452× |
| sieve | 0.9018× | 2.1027× | 0.9022× | 0.9951× | 0.9954× | 0.9947× | 0.3455× |
| strings | 0.8724× | 1.6888× | 0.9054× | 0.3816× | 0.3708× | 0.9510× | 0.3817× |
| Geometric mean | 0.9116× | 2.2331× | 0.9262× | 0.7985× | 0.7921× | 0.9589× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 63.91 (62.76–67.04) | 445.20 (424.20–477.82) | 67.19 (65.06–68.01) | 167.56 (162.88–173.57) | 1.39 (1.34–1.41) | 1.49 (1.42–1.52) |
| collatz | 65.09 (64.65–66.73) | 410.01 (404.83–411.21) | 67.10 (65.29–67.88) | 164.84 (156.87–172.32) | 70.60 (70.09–72.60) | 71.81 (70.55–73.43) |
| recursion | 63.57 (61.63–65.50) | 419.95 (403.92–444.77) | 61.01 (59.57–63.05) | 155.72 (153.10–160.15) | 87.54 (85.76–91.42) | 68.54 (68.08–69.72) |
| sieve | 69.59 (69.02–75.01) | 421.63 (417.88–425.83) | 73.67 (71.52–75.08) | 154.91 (148.80–163.95) | 37.88 (34.75–39.55) | 37.69 (34.45–38.95) |
| strings | 106.32 (99.93–113.56) | 473.71 (452.35–541.04) | 101.88 (100.16–104.68) | 172.06 (166.20–179.23) | 36.37 (35.87–36.94) | 13.88 (13.52–14.10) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
