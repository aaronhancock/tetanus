# Performance targets

- Fresh / 0.6 mean 0.9135× exceeds 0.90×

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9404× | 2.5556× | 0.9467× | 0.9717× | 0.9810× | 0.9700× | 0.3451× |
| collatz | 0.9329× | 2.5611× | 0.9417× | 1.0115× | 1.0115× | 0.9400× | 0.3451× |
| recursion | 0.9226× | 2.7577× | 0.9400× | 0.7784× | 0.7755× | 0.9400× | 0.3452× |
| sieve | 0.8868× | 2.0799× | 0.9007× | 1.0068× | 1.0055× | 0.9947× | 0.3455× |
| strings | 0.8864× | 1.6663× | 0.9076× | 0.3832× | 0.3761× | 0.9604× | 0.3817× |
| Geometric mean | 0.9135× | 2.2869× | 0.9271× | 0.7835× | 0.7812× | 0.9608× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 62.62 (61.90–63.34) | 416.67 (398.43–438.48) | 63.60 (62.04–65.67) | 162.53 (161.11–165.36) | 1.30 (1.26–1.36) | 1.27 (1.21–1.38) |
| collatz | 64.40 (63.92–64.79) | 425.58 (409.44–438.88) | 65.78 (65.42–66.72) | 168.48 (166.48–170.30) | 73.06 (72.76–73.45) | 73.89 (73.56–74.53) |
| recursion | 62.73 (62.01–64.89) | 444.45 (424.54–462.72) | 62.15 (61.04–64.28) | 171.39 (167.79–176.69) | 92.44 (88.93–100.26) | 71.95 (70.08–75.82) |
| sieve | 76.76 (75.18–83.87) | 508.55 (496.07–533.63) | 72.99 (71.69–74.25) | 151.82 (150.67–152.70) | 37.53 (36.96–38.43) | 37.78 (36.82–38.47) |
| strings | 99.83 (98.80–101.50) | 450.62 (421.68–489.40) | 99.54 (97.74–101.37) | 165.87 (163.13–168.84) | 37.24 (36.67–38.65) | 14.27 (14.08–14.52) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
