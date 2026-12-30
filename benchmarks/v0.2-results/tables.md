# Tetanus benchmark tables

Started 2026-12-30T05:02:32 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.55 | 1.44–1.81 | 1.33–2.66 | 1.12 | 0.62 | 0.50 | 72.3% | 1.58 |
| Startup | Tetanus | 1.53 | 1.42–1.87 | 1.34–3.03 | 1.12 | 0.59 | 0.51 | 73.2% | 1.50 |
| Collatz | Rust | 73.23 | 72.55–73.62 | 71.70–76.22 | 72.65 | 71.61 | 0.95 | 99.2% | 1.58 |
| Collatz | Tetanus | 74.17 | 73.50–74.37 | 72.51–75.74 | 73.49 | 72.50 | 0.84 | 99.2% | 1.45 |
| Fibonacci | Rust | 86.53 | 85.96–87.50 | 84.74–90.12 | 85.97 | 85.01 | 1.03 | 99.4% | 1.58 |
| Fibonacci | Tetanus | 68.02 | 67.63–68.68 | 66.78–70.23 | 67.53 | 66.69 | 0.94 | 99.2% | 1.47 |
| Sieve | Rust | 37.26 | 36.88–37.93 | 35.12–44.20 | 36.57 | 34.97 | 1.58 | 98.1% | 17.59 |
| Sieve | Tetanus | 37.01 | 36.46–37.73 | 34.93–52.20 | 36.30 | 34.77 | 1.49 | 98.1% | 17.50 |
| Strings | Rust | 36.60 | 36.10–36.81 | 35.25–41.39 | 36.03 | 35.34 | 0.72 | 98.6% | 1.61 |
| Strings | Tetanus | 19.24 | 18.97–19.73 | 18.43–22.03 | 18.80 | 18.13 | 0.63 | 97.6% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.997× | 0.892–1.208× | 12/24 |
| Collatz | 1.011× | 1.008–1.014× | 2/24 |
| Fibonacci | 0.785× | 0.778–0.796× | 24/24 |
| Sieve | 0.993× | 0.966–1.021× | 15/24 |
| Strings | 0.529× | 0.523–0.535× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 68.78 | 66.70–71.00 | 64.20–79.74 | 110.12 | 75.38 | 33.71 | 157.0% | 85.98 |
| Startup | Tetanus | 253.56 | 249.92–258.26 | 239.64–272.23 | 324.21 | 223.19 | 99.17 | 125.9% | 133.65 |
| Startup | Emit | 100.95 | 96.42–103.24 | 92.85–108.00 | 26.04 | 9.88 | 16.16 | 26.9% | 47.53 |
| Startup | Blood only | 224.51 | 223.03–233.43 | 219.40–254.66 | 307.34 | 219.55 | 88.13 | 136.7% | 133.10 |
| Collatz | Rust | 64.90 | 63.82–67.38 | 63.44–68.94 | 104.25 | 72.83 | 31.90 | 160.4% | 89.79 |
| Collatz | Tetanus | 247.99 | 242.91–264.26 | 239.13–314.08 | 312.83 | 218.44 | 95.68 | 124.3% | 137.55 |
| Collatz | Emit | 95.17 | 92.10–97.84 | 91.18–107.85 | 21.86 | 8.25 | 13.62 | 23.0% | 46.38 |
| Collatz | Blood only | 215.87 | 211.45–223.69 | 208.70–290.65 | 302.79 | 221.21 | 81.71 | 140.2% | 137.88 |
| Fibonacci | Rust | 60.41 | 59.20–62.01 | 58.71–72.44 | 100.45 | 70.75 | 29.59 | 165.6% | 85.52 |
| Fibonacci | Tetanus | 239.40 | 232.27–241.44 | 228.83–253.79 | 304.11 | 212.81 | 92.13 | 128.2% | 135.48 |
| Fibonacci | Emit | 91.50 | 90.50–96.18 | 85.75–98.11 | 21.80 | 7.83 | 13.84 | 23.3% | 46.20 |
| Fibonacci | Blood only | 210.16 | 207.35–221.12 | 201.95–226.60 | 296.79 | 215.04 | 81.18 | 141.6% | 137.19 |
| Sieve | Rust | 69.75 | 67.66–71.29 | 67.38–74.58 | 111.77 | 79.92 | 31.58 | 157.0% | 95.31 |
| Sieve | Tetanus | 243.80 | 236.01–251.95 | 232.83–272.24 | 313.10 | 217.56 | 94.07 | 129.5% | 133.48 |
| Sieve | Emit | 92.15 | 87.87–102.84 | 76.90–159.79 | 21.20 | 7.93 | 13.48 | 23.4% | 44.82 |
| Sieve | Blood only | 224.33 | 216.03–229.04 | 211.58–256.89 | 298.63 | 214.99 | 82.73 | 133.8% | 131.79 |
| Strings | Rust | 97.47 | 96.94–102.53 | 93.92–113.73 | 139.09 | 107.06 | 32.76 | 139.2% | 100.31 |
| Strings | Tetanus | 252.06 | 246.11–260.12 | 241.27–310.98 | 332.08 | 235.15 | 96.26 | 132.3% | 141.70 |
| Strings | Emit | 92.62 | 90.42–95.73 | 89.10–96.04 | 21.01 | 7.75 | 13.35 | 23.3% | 44.57 |
| Strings | Blood only | 223.64 | 221.32–226.57 | 215.19–328.37 | 324.71 | 238.35 | 86.17 | 143.0% | 142.80 |

## File sizes in bytes

File size change compares the original executables. Stripped sizes come from copies processed with the system strip tool. Code is the Mach-O __text section when available.

| Workload | .rs | .blood | Rust | Tetanus | Rust stripped | Tetanus stripped | Rust code | Tetanus code | File size change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | 345 | 1,033 | 441,400 | 152,308 | 336,264 | 152,328 | 215,592 | 95,632 | -65.5% |
| Collatz | 347 | 702 | 441,320 | 152,308 | 336,232 | 152,312 | 215,636 | 92,880 | -65.5% |
| Fibonacci | 161 | 497 | 441,176 | 152,308 | 336,184 | 152,312 | 215,492 | 92,816 | -65.5% |
| Sieve | 371 | 732 | 441,144 | 152,420 | 336,184 | 152,424 | 215,836 | 100,240 | -65.4% |
| Strings | 331 | 890 | 442,424 | 168,852 | 336,264 | 168,856 | 217,744 | 109,392 | -61.8% |

## Native process counters

On macOS the first three columns after Path come from four additional time -l launches per side. An em dash marks an unavailable counter. The other columns use the main run samples.

| Program | Path | M instructions | M cycles | Footprint (MiB) | Reclaims | Page faults | Voluntary switches | Involuntary switches | Swaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 13.71 | 5.27 | 1.09 | 184 | 0 | 0 | 4 | 0 |
| Startup | Tetanus | 13.07 | 4.97 | 1.08 | 179 | 1 | 0 | 5 | 0 |
| Collatz | Rust | 558.33 | 286.95 | 1.09 | 184 | 0 | 0 | 11.5 | 0 |
| Collatz | Tetanus | 598.11 | 290.57 | 1.06 | 174 | 1 | 0 | 13.5 | 0 |
| Fibonacci | Rust | 1468.86 | 352.78 | 1.09 | 185 | 0 | 0 | 13.5 | 0 |
| Fibonacci | Tetanus | 1618.30 | 275.55 | 1.08 | 175 | 1 | 0 | 11 | 0 |
| Sieve | Rust | 466.06 | 142.91 | 17.09 | 1210 | 0 | 0 | 14.5 | 0 |
| Sieve | Tetanus | 463.37 | 143.94 | 17.06 | 1202 | 1 | 0 | 12 | 0 |
| Strings | Rust | 1012.00 | 144.52 | 1.11 | 186 | 0 | 0 | 6.5 | 0 |
| Strings | Tetanus | 440.07 | 75.97 | 1.08 | 180 | 1 | 0 | 5.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../PROGRESS.md)
