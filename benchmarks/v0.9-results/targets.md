# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9246× | 2.7857× | 0.9419× | 0.9532× | 0.9226× | 0.9700× | 0.3451× |
| collatz | 0.8876× | 2.5099× | 0.9365× | 1.0182× | 1.0122× | 0.9400× | 0.3451× |
| recursion | 0.9041× | 2.8210× | 0.9387× | 0.7792× | 0.7736× | 0.9400× | 0.3452× |
| sieve | 0.8437× | 2.3933× | 0.9002× | 1.0523× | 1.0571× | 0.9947× | 0.3455× |
| strings | 0.8664× | 1.6637× | 0.9072× | 0.3698× | 0.3602× | 0.9604× | 0.3817× |
| Geometric mean | 0.8848× | 2.3934× | 0.9247× | 0.7830× | 0.7725× | 0.9608× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 77.24 (70.70–92.92) | 582.84 (542.66–1157.52) | 76.93 (75.87–78.91) | 214.29 (209.15–222.94) | 1.89 (1.75–2.22) | 1.80 (1.66–2.06) |
| collatz | 78.05 (75.41–89.27) | 529.98 (512.31–549.83) | 79.14 (75.58–83.17) | 198.62 (193.95–205.49) | 75.83 (74.83–77.57) | 77.21 (76.53–79.89) |
| recursion | 71.86 (70.48–76.03) | 543.43 (524.91–563.79) | 71.48 (68.16–74.43) | 201.64 (195.17–212.61) | 93.99 (90.69–97.65) | 73.24 (71.20–77.38) |
| sieve | 96.04 (87.65–104.00) | 507.57 (503.75–521.58) | 87.50 (81.02–111.24) | 209.42 (194.74–234.03) | 64.31 (60.12–69.96) | 67.67 (61.27–73.10) |
| strings | 164.63 (154.44–173.88) | 821.74 (759.06–992.05) | 132.22 (126.71–150.73) | 219.96 (209.12–232.66) | 41.65 (39.89–47.80) | 15.40 (14.96–19.27) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
