# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.8310× | 2.4289× | 0.9368× | 0.9845× | 0.9946× | 0.9703× | 0.3451× |
| collatz | 0.9295× | 2.4715× | 0.9299× | 1.0137× | 1.0140× | 0.9406× | 0.3451× |
| recursion | 0.8795× | 2.5173× | 0.9354× | 0.7796× | 0.7797× | 0.9406× | 0.3452× |
| sieve | 0.9147× | 2.1721× | 0.8983× | 1.0153× | 1.0109× | 0.9956× | 0.3455× |
| strings | 0.8275× | 1.8751× | 0.9041× | 0.3652× | 0.3612× | 0.9515× | 0.3817× |
| Geometric mean | 0.8754× | 2.2795× | 0.9208× | 0.7799× | 0.7791× | 0.9595× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 75.52 (73.79–96.72) | 520.79 (515.51–552.16) | 74.16 (70.92–78.47) | 180.12 (177.74–183.93) | 1.56 (1.51–1.60) | 1.54 (1.51–1.62) |
| collatz | 71.76 (70.57–76.88) | 435.17 (426.53–445.08) | 71.00 (69.07–72.03) | 175.48 (171.93–179.78) | 73.24 (73.14–73.44) | 74.25 (74.09–74.70) |
| recursion | 70.68 (69.72–71.77) | 436.54 (427.88–450.73) | 74.56 (71.45–76.37) | 187.70 (184.78–193.16) | 91.77 (90.58–94.47) | 71.54 (70.83–73.17) |
| sieve | 96.41 (86.52–133.55) | 494.03 (465.71–518.95) | 82.93 (82.00–86.82) | 180.13 (174.73–185.07) | 44.05 (42.87–46.15) | 44.73 (43.03–45.94) |
| strings | 138.43 (125.30–153.06) | 487.21 (479.91–492.05) | 122.86 (117.34–130.53) | 230.37 (201.46–258.81) | 48.27 (44.56–52.90) | 17.63 (16.81–18.80) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
