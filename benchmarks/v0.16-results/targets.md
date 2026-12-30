# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.8728× | 2.7026× | 0.9453× | 0.9563× | 0.9683× | 0.9700× | 0.3451× |
| collatz | 0.9118× | 2.1490× | 0.9367× | 1.0024× | 0.9668× | 0.9400× | 0.3451× |
| recursion | 0.9071× | 2.6532× | 0.9370× | 0.7872× | 0.7853× | 0.9400× | 0.3452× |
| sieve | 0.8133× | 2.2420× | 0.9017× | 1.0345× | 1.0221× | 0.9947× | 0.3455× |
| strings | 0.8750× | 1.7080× | 0.9074× | 0.3699× | 0.3630× | 0.9510× | 0.3817× |
| Geometric mean | 0.8753× | 2.2604× | 0.9255× | 0.7800× | 0.7712× | 0.9589× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 80.58 (76.28–84.28) | 641.06 (613.97–668.54) | 72.83 (72.35–73.50) | 196.82 (188.71–217.24) | 1.67 (1.54–1.75) | 1.60 (1.53–1.74) |
| collatz | 78.46 (75.32–85.77) | 485.58 (449.27–524.65) | 127.85 (120.78–150.78) | 274.76 (255.37–290.72) | 94.01 (91.23–101.70) | 94.23 (87.39–100.91) |
| recursion | 79.20 (75.54–82.84) | 539.80 (531.59–550.24) | 69.91 (68.31–75.18) | 185.49 (178.65–195.73) | 91.99 (90.58–95.12) | 72.41 (71.32–73.89) |
| sieve | 78.90 (73.05–88.18) | 433.66 (415.23–499.85) | 74.18 (71.95–89.10) | 166.30 (156.54–184.55) | 45.83 (43.87–53.15) | 47.41 (43.90–51.34) |
| strings | 103.34 (98.16–113.02) | 430.12 (418.36–450.34) | 103.47 (101.13–104.13) | 176.72 (173.72–181.04) | 40.86 (39.84–42.54) | 15.11 (14.59–15.59) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
