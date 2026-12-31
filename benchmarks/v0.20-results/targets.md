# Performance targets

- Fresh / 0.6 mean 0.9100× exceeds 0.90×

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 1.0417× | 2.5995× | 0.9406× | 0.9807× | 0.9846× | 0.9703× | 0.3451× |
| collatz | 0.9055× | 2.4248× | 0.9344× | 1.0132× | 1.0134× | 0.9406× | 0.3451× |
| recursion | 0.9576× | 2.5013× | 0.9366× | 0.7890× | 0.7903× | 0.9406× | 0.3452× |
| sieve | 0.8181× | 2.1688× | 0.8991× | 0.9863× | 0.9846× | 0.9956× | 0.3455× |
| strings | 0.8447× | 1.6405× | 0.9046× | 0.3821× | 0.3740× | 0.9515× | 0.3817× |
| Geometric mean | 0.9100× | 2.2376× | 0.9229× | 0.7836× | 0.7809× | 0.9595× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 74.05 (68.72–94.57) | 466.44 (453.12–502.51) | 69.70 (68.92–71.76) | 181.18 (178.93–188.37) | 1.57 (1.54–1.62) | 1.54 (1.51–1.60) |
| collatz | 83.12 (77.01–92.59) | 505.29 (478.48–545.66) | 72.14 (71.38–75.11) | 174.91 (169.91–180.21) | 73.47 (73.34–73.95) | 74.44 (74.33–74.70) |
| recursion | 80.47 (79.13–81.92) | 511.63 (466.00–607.25) | 68.72 (65.14–69.50) | 171.89 (167.43–173.66) | 88.56 (87.41–91.02) | 69.87 (69.17–70.90) |
| sieve | 81.62 (80.40–120.48) | 457.72 (439.43–496.03) | 76.62 (74.97–78.72) | 166.18 (160.16–172.44) | 38.12 (37.01–41.41) | 37.60 (36.70–38.34) |
| strings | 109.46 (107.50–123.02) | 447.22 (438.81–461.07) | 106.24 (105.18–107.99) | 174.29 (172.74–175.95) | 37.41 (37.21–38.12) | 14.29 (14.17–14.46) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
