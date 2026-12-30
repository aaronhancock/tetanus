# Tetanus benchmark tables

Started 2026-12-30T19:12:11 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.89 | 1.75–2.22 | 1.48–3.06 | 1.37 | 0.69 | 0.68 | 71.9% | 1.56 |
| Startup | Tetanus | 1.80 | 1.66–2.06 | 1.44–2.94 | 1.26 | 0.67 | 0.60 | 71.7% | 1.52 |
| Collatz | Rust | 75.83 | 74.83–77.57 | 74.29–88.84 | 73.99 | 72.53 | 1.41 | 97.6% | 1.56 |
| Collatz | Tetanus | 77.21 | 76.53–79.89 | 74.57–84.16 | 74.89 | 73.39 | 1.51 | 97.0% | 1.47 |
| Fibonacci | Rust | 93.99 | 90.69–97.65 | 88.90–109.08 | 91.97 | 90.40 | 1.24 | 97.8% | 1.56 |
| Fibonacci | Tetanus | 73.24 | 71.20–77.38 | 67.98–99.52 | 71.14 | 69.76 | 1.35 | 97.4% | 1.47 |
| Sieve | Rust | 64.31 | 60.12–69.96 | 54.34–158.08 | 58.45 | 54.87 | 3.85 | 90.8% | 17.58 |
| Sieve | Tetanus | 67.67 | 61.27–73.10 | 59.30–86.44 | 61.79 | 56.94 | 4.23 | 91.0% | 17.48 |
| Strings | Rust | 41.65 | 39.89–47.80 | 38.09–68.92 | 39.63 | 38.12 | 1.47 | 95.0% | 1.58 |
| Strings | Tetanus | 15.40 | 14.96–19.27 | 13.53–47.16 | 14.27 | 13.19 | 1.08 | 92.5% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.983× | 0.864–1.072× | 14/24 |
| Collatz | 1.019× | 1.004–1.034× | 4/24 |
| Fibonacci | 0.784× | 0.762–0.806× | 23/24 |
| Sieve | 1.037× | 0.967–1.085× | 9/24 |
| Strings | 0.377× | 0.360–0.381× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 76.93 | 75.87–78.91 | 73.29–115.01 | 118.69 | 79.43 | 39.95 | 149.5% | 85.91 |
| Startup | Tetanus | 214.29 | 209.15–222.94 | 191.21–288.67 | 255.10 | 178.93 | 78.64 | 119.5% | 131.38 |
| Startup | Emit | 103.29 | 92.89–113.77 | 88.75–159.95 | 30.36 | 10.86 | 19.32 | 29.0% | 47.67 |
| Startup | Blood only | 304.19 | 292.62–321.05 | 253.28–433.44 | 361.78 | 251.86 | 109.92 | 121.0% | 134.09 |
| Collatz | Rust | 79.14 | 75.58–83.17 | 73.46–86.30 | 115.98 | 79.25 | 38.75 | 146.5% | 89.68 |
| Collatz | Tetanus | 198.62 | 193.95–205.49 | 184.86–214.46 | 241.90 | 166.34 | 73.93 | 120.5% | 128.42 |
| Collatz | Emit | 103.19 | 85.54–117.60 | 75.27–163.25 | 26.79 | 8.89 | 17.51 | 28.6% | 46.30 |
| Collatz | Blood only | 263.21 | 249.77–284.08 | 238.79–311.67 | 329.96 | 234.47 | 98.73 | 125.9% | 135.95 |
| Fibonacci | Rust | 71.48 | 68.16–74.43 | 65.92–78.59 | 105.38 | 70.03 | 35.57 | 147.6% | 85.59 |
| Fibonacci | Tetanus | 201.64 | 195.17–212.61 | 183.50–253.13 | 246.56 | 169.16 | 78.54 | 122.7% | 128.08 |
| Fibonacci | Emit | 89.06 | 86.27–104.25 | 80.16–256.85 | 26.15 | 8.75 | 17.38 | 28.4% | 46.15 |
| Fibonacci | Blood only | 281.52 | 274.01–292.64 | 241.92–313.57 | 328.95 | 232.10 | 97.37 | 120.2% | 136.91 |
| Sieve | Rust | 87.50 | 81.02–111.24 | 78.05–279.87 | 125.34 | 86.83 | 41.68 | 140.2% | 94.89 |
| Sieve | Tetanus | 209.42 | 194.74–234.03 | 174.48–299.96 | 243.33 | 167.11 | 77.33 | 117.3% | 126.73 |
| Sieve | Emit | 110.13 | 88.21–119.67 | 80.17–131.57 | 28.93 | 9.48 | 19.45 | 29.7% | 44.84 |
| Sieve | Blood only | 307.46 | 273.30–373.54 | 239.89–441.42 | 345.73 | 241.31 | 104.42 | 114.3% | 134.92 |
| Strings | Rust | 132.22 | 126.71–150.73 | 108.04–289.34 | 166.71 | 120.43 | 45.79 | 125.7% | 99.52 |
| Strings | Tetanus | 219.96 | 209.12–232.66 | 202.97–379.31 | 269.41 | 187.85 | 80.06 | 121.1% | 136.76 |
| Strings | Emit | 90.19 | 85.00–98.08 | 77.13–136.13 | 29.18 | 9.42 | 19.76 | 32.9% | 44.71 |
| Strings | Blood only | 290.36 | 286.29–324.51 | 253.65–474.45 | 366.32 | 260.39 | 105.94 | 124.4% | 141.51 |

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
| Startup | Rust | 13.83 | 6.30 | 1.09 | 182.5 | 0 | 0 | 8 | 0 |
| Startup | Tetanus | 13.17 | 6.07 | 1.09 | 180 | 1 | 0 | 6 | 0 |
| Collatz | Rust | 561.14 | 289.94 | 1.09 | 183 | 0 | 0 | 196.5 | 0 |
| Collatz | Tetanus | 601.52 | 292.53 | 1.08 | 175 | 1 | 0 | 253 | 0 |
| Fibonacci | Rust | 1471.30 | 355.36 | 1.09 | 182 | 0 | 0 | 175.5 | 0 |
| Fibonacci | Tetanus | 1620.00 | 275.53 | 1.08 | 175 | 1 | 0 | 176 | 0 |
| Sieve | Rust | 472.81 | 226.31 | 17.08 | 1208 | 0 | 0 | 442 | 0 |
| Sieve | Tetanus | 471.45 | 230.63 | 17.05 | 1201 | 1 | 0 | 464.5 | 0 |
| Strings | Rust | 1014.00 | 150.84 | 1.09 | 184 | 0 | 0 | 247.5 | 0 |
| Strings | Tetanus | 287.71 | 55.81 | 1.08 | 180 | 1 | 0 | 87 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V09.md)
