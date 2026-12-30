# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9007× | 2.6623× | 0.9439× | 1.0046× | 1.0418× | 0.9700× | 0.3451× |
| collatz | 0.8985× | 2.6956× | 0.9386× | 1.0115× | 1.0130× | 0.9400× | 0.3451× |
| recursion | 0.9326× | 2.6128× | 0.9388× | 0.7604× | 0.7584× | 0.9400× | 0.3452× |
| sieve | 0.8795× | 2.1486× | 0.9031× | 0.9905× | 0.9897× | 0.9947× | 0.3455× |
| strings | 0.8889× | 1.7392× | 0.9084× | 0.3810× | 0.3718× | 0.9557× | 0.3817× |
| Geometric mean | 0.8999× | 2.3394× | 0.9264× | 0.7815× | 0.7831× | 0.9598× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 77.12 (72.71–81.95) | 452.16 (441.55–465.00) | 66.91 (65.68–72.39) | 178.14 (168.13–193.22) | 1.83 (1.62–2.07) | 1.84 (1.61–2.00) |
| collatz | 90.16 (88.14–92.07) | 548.58 (526.18–581.35) | 68.54 (66.90–72.23) | 184.75 (176.20–196.70) | 73.50 (72.46–74.44) | 74.35 (73.72–75.69) |
| recursion | 62.69 (61.25–64.85) | 460.21 (444.76–484.15) | 63.05 (60.33–63.38) | 164.73 (158.70–169.03) | 93.14 (90.81–101.21) | 70.82 (69.72–77.07) |
| sieve | 75.53 (73.79–77.41) | 439.12 (431.58–448.87) | 73.84 (71.77–75.83) | 158.66 (153.88–160.75) | 37.50 (36.88–38.40) | 37.15 (36.74–38.44) |
| strings | 102.42 (100.54–104.46) | 416.54 (415.01–423.12) | 99.38 (97.70–100.77) | 172.84 (165.56–181.14) | 37.58 (37.25–38.41) | 14.32 (13.98–14.52) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
