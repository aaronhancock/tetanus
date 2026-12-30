# Performance targets

- Fresh / 0.6 mean 0.9078× exceeds 0.90×

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9242× | 2.6855× | 0.9443× | 0.9735× | 0.9687× | 0.9700× | 0.3451× |
| collatz | 0.9192× | 2.6673× | 0.9367× | 1.0099× | 1.0126× | 0.9400× | 0.3451× |
| recursion | 0.9779× | 2.7573× | 0.9388× | 0.7972× | 0.7937× | 0.9400× | 0.3452× |
| sieve | 0.8585× | 2.1205× | 0.9016× | 0.9245× | 0.9627× | 0.9947× | 0.3455× |
| strings | 0.8643× | 1.5977× | 0.9049× | 0.3769× | 0.3684× | 0.9604× | 0.3817× |
| Geometric mean | 0.9078× | 2.3179× | 0.9251× | 0.7713× | 0.7731× | 0.9608× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 84.41 (74.23–143.66) | 471.49 (455.37–554.19) | 67.98 (64.40–71.24) | 182.57 (177.23–192.15) | 1.43 (1.37–1.47) | 1.39 (1.35–1.52) |
| collatz | 68.85 (67.04–75.19) | 444.68 (437.56–455.82) | 70.11 (68.69–73.13) | 187.02 (174.09–197.44) | 73.07 (72.23–74.07) | 73.80 (73.17–74.55) |
| recursion | 67.39 (64.41–70.21) | 460.59 (451.35–471.85) | 64.25 (63.48–65.53) | 177.17 (173.80–184.64) | 87.78 (86.56–89.29) | 69.98 (69.06–70.71) |
| sieve | 153.46 (137.22–180.04) | 998.13 (973.68–1054.81) | 98.22 (95.56–122.77) | 208.26 (197.18–213.50) | 51.75 (43.42–63.04) | 47.84 (39.89–58.43) |
| strings | 208.08 (179.24–223.17) | 699.06 (624.30–920.27) | 103.34 (101.24–108.48) | 165.10 (162.92–176.40) | 37.43 (36.70–37.85) | 14.11 (13.92–14.31) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
