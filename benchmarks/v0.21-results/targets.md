# Performance targets

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.8701× | 2.7921× | 0.9440× | 0.9790× | 0.9353× | 0.9697× | 0.3451× |
| collatz | 0.8899× | 2.4357× | 0.9362× | 1.0019× | 1.0018× | 0.9495× | 0.3451× |
| recursion | 0.9003× | 2.6531× | 0.9353× | 0.7687× | 0.7704× | 0.9495× | 0.3452× |
| sieve | 0.8582× | 2.1420× | 0.9000× | 1.0217× | 1.0188× | 0.9956× | 0.3455× |
| strings | 0.8236× | 1.7031× | 0.9067× | 0.3569× | 0.3509× | 0.9608× | 0.3817× |
| Geometric mean | 0.8680× | 2.3103× | 0.9243× | 0.7724× | 0.7627× | 0.9649× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 81.09 (80.66–83.39) | 586.40 (528.97–665.00) | 78.78 (75.51–83.50) | 219.97 (194.74–225.55) | 1.61 (1.50–1.78) | 1.58 (1.41–1.69) |
| collatz | 70.22 (67.70–73.66) | 440.21 (433.23–453.98) | 86.31 (83.65–90.81) | 210.21 (201.42–213.75) | 83.48 (82.63–85.64) | 83.63 (82.45–87.09) |
| recursion | 87.41 (85.86–91.75) | 626.20 (610.44–651.85) | 78.48 (77.04–78.97) | 208.21 (191.95–225.82) | 94.30 (92.58–101.80) | 72.49 (71.88–74.22) |
| sieve | 78.56 (77.68–81.06) | 460.67 (457.02–477.29) | 91.67 (90.25–95.94) | 196.35 (190.71–204.08) | 53.91 (50.40–59.75) | 55.08 (50.35–63.30) |
| strings | 120.08 (117.87–123.00) | 523.90 (518.60–534.43) | 131.80 (124.91–140.75) | 224.46 (206.83–230.33) | 45.47 (43.27–47.28) | 16.23 (15.71–16.56) |

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
