# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9191× | 2.6231× | 0.9442× | 1.0191× | 1.0174× | 0.9700× | 0.3451× |
| collatz | 0.9155× | 2.8171× | 0.9380× | 1.0072× | 1.0105× | 0.9400× | 0.3451× |
| recursion | 0.9109× | 2.6185× | 0.9413× | 0.7802× | 0.7790× | 0.9400× | 0.3452× |
| sieve | 0.8686× | 2.0922× | 0.9002× | 0.9619× | 0.9654× | 0.9947× | 0.3455× |
| strings | 0.8789× | 1.6254× | 0.9068× | 0.3806× | 0.3730× | 0.9510× | 0.3817× |
| Geometric mean | 0.8983× | 2.3102× | 0.9259× | 0.7824× | 0.7798× | 0.9589× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 63.28 (62.28–65.06) | 401.70 (393.14–477.70) | 73.35 (67.12–81.05) | 192.40 (169.79–201.13) | 1.24 (1.18–1.26) | 1.26 (1.20–1.29) |
| collatz | 67.93 (66.85–68.87) | 427.12 (414.90–441.05) | 76.10 (72.42–86.38) | 214.39 (185.46–233.78) | 72.82 (72.02–75.17) | 73.34 (72.71–76.00) |
| recursion | 64.52 (63.88–65.99) | 425.48 (424.76–426.11) | 64.42 (63.21–65.17) | 168.69 (164.08–182.94) | 88.52 (87.57–90.65) | 69.06 (68.50–70.00) |
| sieve | 75.10 (72.41–83.29) | 415.24 (395.44–436.77) | 83.37 (81.34–85.87) | 174.43 (166.62–178.84) | 42.01 (40.17–44.58) | 40.41 (38.96–44.09) |
| strings | 105.34 (101.46–117.09) | 465.33 (460.60–469.98) | 101.47 (100.11–102.29) | 164.92 (164.29–169.10) | 37.22 (36.92–37.60) | 14.17 (14.00–14.40) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
