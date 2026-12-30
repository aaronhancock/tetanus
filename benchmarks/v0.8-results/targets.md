# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9353× | 2.8018× | 0.9438× | 0.9950× | 1.0015× | 0.9700× | 0.3451× |
| collatz | 0.9246× | 2.5902× | 0.9392× | 1.0138× | 1.0121× | 0.9400× | 0.3451× |
| recursion | 0.9017× | 2.6172× | 0.9392× | 0.7882× | 0.7879× | 0.9400× | 0.3452× |
| sieve | 0.8355× | 2.2853× | 0.9023× | 0.9920× | 0.9938× | 0.9947× | 0.3455× |
| strings | 0.8973× | 1.7204× | 0.9065× | 0.3791× | 0.3721× | 0.9510× | 0.3817× |
| Geometric mean | 0.8982× | 2.3694× | 0.9260× | 0.7855× | 0.7835× | 0.9589× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 82.92 (75.47–115.20) | 470.55 (453.85–579.25) | 69.43 (67.56–71.21) | 194.53 (182.12–199.23) | 1.41 (1.32–1.54) | 1.40 (1.26–1.50) |
| collatz | 70.02 (67.09–75.44) | 442.10 (429.14–452.69) | 66.28 (64.07–70.14) | 171.67 (167.03–175.77) | 73.18 (72.73–73.91) | 74.19 (73.61–74.67) |
| recursion | 62.48 (60.19–65.43) | 413.11 (408.56–426.67) | 68.71 (66.95–76.82) | 179.82 (175.98–190.56) | 87.69 (86.75–88.28) | 69.12 (68.22–71.01) |
| sieve | 79.91 (78.28–100.53) | 435.26 (427.07–444.95) | 76.72 (74.21–102.69) | 175.33 (169.79–197.72) | 37.41 (36.37–39.06) | 37.11 (36.35–40.17) |
| strings | 101.93 (97.58–123.02) | 430.12 (421.47–439.60) | 99.58 (96.77–101.89) | 171.33 (159.91–180.14) | 36.05 (35.40–36.39) | 13.67 (13.44–13.88) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
