# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9549× | 2.7703× | 0.9426× | 0.9305× | 0.9702× | 0.9700× | 0.3451× |
| collatz | 1.0002× | 2.4723× | 0.9397× | 1.0113× | 1.0111× | 0.9400× | 0.3451× |
| recursion | 0.8360× | 2.6775× | 0.9329× | 0.7680× | 0.7664× | 0.9400× | 0.3452× |
| sieve | 0.8443× | 2.0952× | 0.9043× | 0.9686× | 0.9657× | 0.9947× | 0.3455× |
| strings | 0.8462× | 1.6524× | 0.9083× | 0.3831× | 0.3740× | 0.9604× | 0.3817× |
| Geometric mean | 0.8938× | 2.2937× | 0.9254× | 0.7686× | 0.7705× | 0.9608× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 64.54 (63.53–65.55) | 471.41 (463.41–480.76) | 83.96 (76.19–85.36) | 232.58 (216.89–255.26) | 1.44 (1.35–1.56) | 1.34 (1.27–1.43) |
| collatz | 68.53 (68.03–69.10) | 467.11 (463.26–477.05) | 69.38 (67.63–74.73) | 171.54 (166.41–186.61) | 73.94 (73.18–76.80) | 74.77 (74.18–75.47) |
| recursion | 66.54 (62.16–71.61) | 454.97 (440.76–475.80) | 62.83 (61.98–63.35) | 168.21 (163.50–174.48) | 92.11 (90.00–93.57) | 70.74 (69.53–72.21) |
| sieve | 73.96 (72.66–93.30) | 409.88 (407.55–415.74) | 72.79 (71.49–73.80) | 152.52 (151.27–154.88) | 38.65 (37.05–39.41) | 37.44 (36.55–38.98) |
| strings | 105.74 (98.91–112.25) | 444.88 (425.14–462.86) | 101.00 (100.29–103.02) | 166.90 (164.83–175.78) | 36.69 (36.26–37.10) | 14.06 (13.78–14.30) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
