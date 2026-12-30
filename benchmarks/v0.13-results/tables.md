# Tetanus benchmark tables

Started 2026-12-30T21:17:20 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.66 | 1.56–1.96 | 1.37–2.24 | 1.22 | 0.66 | 0.55 | 73.4% | 1.56 |
| Startup | Tetanus | 1.68 | 1.56–1.97 | 1.37–3.16 | 1.20 | 0.63 | 0.58 | 71.8% | 1.52 |
| Collatz | Rust | 74.60 | 74.29–75.25 | 73.58–91.21 | 73.35 | 71.94 | 1.43 | 98.4% | 1.56 |
| Collatz | Tetanus | 75.32 | 75.02–75.97 | 74.63–77.35 | 74.14 | 72.71 | 1.45 | 98.5% | 1.47 |
| Fibonacci | Rust | 91.36 | 90.03–93.02 | 88.08–95.27 | 89.98 | 88.31 | 1.65 | 98.5% | 1.56 |
| Fibonacci | Tetanus | 70.82 | 70.06–71.68 | 68.94–95.08 | 69.72 | 68.14 | 1.50 | 98.4% | 1.47 |
| Sieve | Rust | 42.05 | 40.11–43.04 | 39.41–48.55 | 40.70 | 38.75 | 2.12 | 97.0% | 17.58 |
| Sieve | Tetanus | 41.27 | 40.35–42.67 | 38.02–50.89 | 40.02 | 38.04 | 2.11 | 96.9% | 17.48 |
| Strings | Rust | 37.29 | 36.99–37.79 | 36.81–42.32 | 36.41 | 35.36 | 1.09 | 97.7% | 1.58 |
| Strings | Tetanus | 14.24 | 14.05–14.40 | 13.66–17.53 | 13.51 | 12.75 | 0.77 | 95.3% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.998× | 0.908–1.094× | 12/24 |
| Collatz | 1.011× | 1.007–1.019× | 3/24 |
| Fibonacci | 0.774× | 0.762–0.790× | 23/24 |
| Sieve | 0.986× | 0.966–1.037× | 14/24 |
| Strings | 0.379× | 0.376–0.385× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 68.09 | 67.77–68.96 | 67.26–70.66 | 107.04 | 72.36 | 34.55 | 157.1% | 85.93 |
| Startup | Tetanus | 180.91 | 176.63–183.31 | 173.16–250.37 | 239.85 | 173.40 | 66.28 | 132.4% | 131.34 |
| Startup | Emit | 82.65 | 81.06–88.29 | 79.51–106.71 | 26.56 | 9.83 | 16.67 | 31.8% | 47.68 |
| Startup | Blood only | 235.54 | 233.44–243.51 | 229.03–284.00 | 328.68 | 237.85 | 90.98 | 138.4% | 134.73 |
| Collatz | Rust | 68.39 | 68.05–69.39 | 66.87–72.71 | 109.79 | 75.78 | 34.57 | 159.0% | 89.75 |
| Collatz | Tetanus | 171.61 | 169.76–172.59 | 168.61–177.65 | 230.48 | 165.79 | 65.33 | 133.7% | 128.39 |
| Collatz | Emit | 83.34 | 79.99–88.95 | 79.16–95.18 | 24.14 | 8.36 | 15.67 | 28.1% | 46.38 |
| Collatz | Blood only | 226.26 | 225.21–227.97 | 217.06–232.11 | 314.18 | 225.77 | 88.23 | 139.0% | 136.59 |
| Fibonacci | Rust | 65.57 | 64.75–66.93 | 63.92–69.60 | 106.34 | 73.04 | 33.88 | 161.2% | 85.55 |
| Fibonacci | Tetanus | 169.77 | 169.55–172.66 | 169.10–178.34 | 227.04 | 162.31 | 64.90 | 133.9% | 127.75 |
| Fibonacci | Emit | 80.85 | 79.55–83.66 | 77.62–89.18 | 24.30 | 8.11 | 16.13 | 29.4% | 46.34 |
| Fibonacci | Blood only | 225.72 | 224.87–226.99 | 223.00–232.98 | 318.66 | 228.86 | 89.42 | 139.1% | 136.63 |
| Sieve | Rust | 76.13 | 75.28–77.58 | 74.44–78.90 | 116.94 | 81.25 | 36.45 | 152.3% | 94.88 |
| Sieve | Tetanus | 164.01 | 162.33–167.52 | 160.91–169.49 | 221.92 | 158.85 | 63.56 | 135.4% | 126.91 |
| Sieve | Emit | 79.93 | 78.82–81.46 | 76.43–85.72 | 23.44 | 7.95 | 15.47 | 29.7% | 44.79 |
| Sieve | Blood only | 227.58 | 224.39–233.54 | 218.31–238.65 | 311.94 | 222.55 | 88.32 | 136.5% | 134.77 |
| Strings | Rust | 107.70 | 106.17–110.65 | 104.27–143.44 | 149.07 | 111.91 | 37.42 | 137.0% | 100.01 |
| Strings | Tetanus | 178.87 | 175.97–188.98 | 172.70–205.16 | 246.19 | 177.71 | 68.10 | 135.8% | 136.12 |
| Strings | Emit | 82.18 | 79.85–84.16 | 78.11–99.64 | 23.80 | 8.15 | 15.63 | 28.7% | 44.67 |
| Strings | Blood only | 238.10 | 232.59–247.20 | 227.96–266.41 | 333.22 | 242.41 | 93.08 | 141.5% | 141.83 |

## File sizes in bytes

File size change compares the original executables. Stripped sizes come from copies processed with the system strip tool. Code is the Mach-O __text section when available.

| Workload | .rs | .blood | Rust | Tetanus | Rust stripped | Tetanus stripped | Rust code | Tetanus code | File size change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | 345 | 1,081 | 441,400 | 152,324 | 336,264 | 152,344 | 215,592 | 97,808 | -65.5% |
| Collatz | 347 | 705 | 441,320 | 152,308 | 336,232 | 152,312 | 215,636 | 92,816 | -65.5% |
| Fibonacci | 161 | 500 | 441,176 | 152,308 | 336,184 | 152,312 | 215,492 | 92,752 | -65.5% |
| Sieve | 371 | 735 | 441,144 | 152,420 | 336,184 | 152,424 | 215,836 | 100,176 | -65.4% |
| Strings | 331 | 947 | 442,424 | 168,868 | 336,264 | 168,888 | 217,744 | 111,440 | -61.8% |

## Native process counters

On macOS the first three columns after Path come from four additional time -l launches per side. An em dash marks an unavailable counter. The other columns use the main run samples.

| Program | Path | M instructions | M cycles | Footprint (MiB) | Reclaims | Page faults | Voluntary switches | Involuntary switches | Swaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 13.84 | 5.36 | 1.09 | 182 | 0 | 0 | 5.5 | 0 |
| Startup | Tetanus | 13.10 | 5.44 | 1.09 | 180 | 1 | 0 | 7.5 | 0 |
| Collatz | Rust | 559.40 | 288.74 | 1.09 | 182 | 0 | 0 | 149.5 | 0 |
| Collatz | Tetanus | 599.12 | 291.56 | 1.08 | 175 | 1 | 0 | 140.5 | 0 |
| Fibonacci | Rust | 1470.73 | 354.43 | 1.09 | 183 | 0 | 0 | 172 | 0 |
| Fibonacci | Tetanus | 1619.76 | 277.15 | 1.08 | 175 | 1 | 0 | 127 | 0 |
| Sieve | Rust | 466.79 | 155.88 | 17.08 | 1208 | 0 | 0 | 120.5 | 0 |
| Sieve | Tetanus | 464.03 | 156.30 | 17.05 | 1201 | 1 | 0 | 121.5 | 0 |
| Strings | Rust | 1012.56 | 144.52 | 1.08 | 184 | 0 | 0 | 74.5 | 0 |
| Strings | Tetanus | 286.83 | 53.50 | 1.08 | 180 | 1 | 0 | 31 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V13.md)
