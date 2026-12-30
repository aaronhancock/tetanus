# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9598× | 2.6568× | 0.9425× | 1.0085× | 0.9832× | 0.9700× | 0.3451× |
| collatz | 0.8901× | 2.5093× | 0.9331× | 1.0096× | 1.0107× | 0.9400× | 0.3451× |
| recursion | 0.9491× | 2.5892× | 0.9376× | 0.7751× | 0.7749× | 0.9400× | 0.3452× |
| sieve | 0.8734× | 2.1544× | 0.9005× | 0.9815× | 0.9831× | 0.9947× | 0.3455× |
| strings | 0.6922× | 1.6608× | 0.9049× | 0.3817× | 0.3711× | 0.9604× | 0.3817× |
| Geometric mean | 0.8671× | 2.2811× | 0.9235× | 0.7837× | 0.7757× | 0.9608× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 67.70 (67.26–68.14) | 449.70 (444.65–486.95) | 68.09 (67.77–68.96) | 180.91 (176.63–183.31) | 1.66 (1.56–1.96) | 1.68 (1.56–1.97) |
| collatz | 72.22 (70.48–74.14) | 471.87 (464.00–476.70) | 68.39 (68.05–69.39) | 171.61 (169.76–172.59) | 74.60 (74.29–75.25) | 75.32 (75.02–75.97) |
| recursion | 65.04 (64.61–65.72) | 445.13 (442.83–450.48) | 65.57 (64.75–66.93) | 169.77 (169.55–172.66) | 91.36 (90.03–93.02) | 70.82 (70.06–71.68) |
| sieve | 77.16 (76.12–78.18) | 458.72 (452.29–469.13) | 76.13 (75.28–77.58) | 164.01 (162.33–167.52) | 42.05 (40.11–43.04) | 41.27 (40.35–42.67) |
| strings | 106.04 (105.13–106.69) | 473.59 (464.72–482.14) | 107.70 (106.17–110.65) | 178.87 (175.97–188.98) | 37.29 (36.99–37.79) | 14.24 (14.05–14.40) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
