# Performance targets

- Fresh / 0.6 mean 0.9131× exceeds 0.90×

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9373× | 2.6505× | 0.9430× | 0.9947× | 0.9819× | 0.9700× | 0.3451× |
| collatz | 0.9043× | 2.5266× | 0.9396× | 1.0130× | 1.0124× | 0.9400× | 0.3451× |
| recursion | 1.0119× | 2.6743× | 0.9329× | 0.7624× | 0.7667× | 0.9400× | 0.3452× |
| sieve | 0.8452× | 2.3419× | 0.9002× | 0.9908× | 0.9900× | 0.9947× | 0.3455× |
| strings | 0.8754× | 1.6487× | 0.9045× | 0.3847× | 0.3751× | 0.9510× | 0.3817× |
| Geometric mean | 0.9131× | 2.3332× | 0.9239× | 0.7822× | 0.7769× | 0.9589× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 71.13 (66.21–76.75) | 546.69 (503.26–587.39) | 66.02 (64.89–70.31) | 174.99 (167.70–191.28) | 1.28 (1.26–1.32) | 1.27 (1.24–1.29) |
| collatz | 66.22 (64.91–68.50) | 439.10 (434.42–457.30) | 66.12 (65.99–66.32) | 167.06 (164.82–172.12) | 72.91 (72.79–73.49) | 73.85 (73.57–74.32) |
| recursion | 61.99 (61.64–66.28) | 417.82 (415.47–426.42) | 64.01 (63.29–66.29) | 171.18 (166.61–175.72) | 92.27 (90.00–93.96) | 70.35 (69.18–72.08) |
| sieve | 75.87 (74.19–96.28) | 449.37 (436.79–464.07) | 72.38 (70.19–74.99) | 169.51 (155.07–175.06) | 37.15 (36.69–37.80) | 36.81 (35.82–37.32) |
| strings | 98.77 (98.10–102.25) | 442.30 (438.35–446.99) | 101.21 (100.31–106.93) | 166.87 (165.40–167.49) | 37.20 (36.82–37.88) | 14.31 (14.10–14.52) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
