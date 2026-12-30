# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.8954× | 2.7675× | 0.9389× | 1.0097× | 1.0175× | 0.9703× | 0.3451× |
| collatz | 0.8860× | 2.7320× | 0.9368× | 1.0114× | 1.0197× | 0.9406× | 0.3451× |
| recursion | 0.9311× | 2.5742× | 0.9322× | 0.7977× | 0.7942× | 0.9406× | 0.3452× |
| sieve | 0.8913× | 2.1507× | 0.9022× | 0.9592× | 0.9754× | 0.9956× | 0.3455× |
| strings | 0.8462× | 1.7611× | 0.9024× | 0.3821× | 0.3717× | 0.9515× | 0.3817× |
| Geometric mean | 0.8896× | 2.3633× | 0.9223× | 0.7852× | 0.7854× | 0.9595× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 73.34 (72.63–226.87) | 491.47 (467.07–589.62) | 74.77 (71.18–76.14) | 206.94 (186.16–222.36) | 1.70 (1.59–1.92) | 1.72 (1.65–1.85) |
| collatz | 95.80 (91.64–109.85) | 565.30 (553.63–589.31) | 84.57 (82.76–94.30) | 231.06 (225.68–246.89) | 79.86 (76.15–82.02) | 80.77 (78.03–83.94) |
| recursion | 132.34 (81.80–367.72) | 552.42 (519.03–697.21) | 72.68 (71.98–78.57) | 187.10 (184.66–197.65) | 87.78 (86.93–89.38) | 70.03 (69.21–71.05) |
| sieve | 83.82 (83.12–122.48) | 425.60 (424.68–439.74) | 78.82 (77.24–80.79) | 169.51 (166.57–170.43) | 45.82 (42.21–49.36) | 43.95 (41.98–45.75) |
| strings | 115.23 (107.66–133.38) | 453.95 (449.16–474.18) | 106.85 (104.79–113.12) | 188.18 (178.80–212.56) | 37.70 (37.22–38.40) | 14.40 (14.28–14.76) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
