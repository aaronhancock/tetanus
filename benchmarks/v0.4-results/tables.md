# Tetanus benchmark tables

Started 2026-12-30T06:52:25 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.29 | 1.19–1.40 | 1.12–1.93 | 0.93 | 0.54 | 0.40 | 72.3% | 1.56 |
| Startup | Tetanus | 1.30 | 1.18–1.36 | 1.09–1.52 | 0.91 | 0.50 | 0.41 | 71.6% | 1.52 |
| Collatz | Rust | 73.23 | 72.71–73.46 | 71.92–77.26 | 72.52 | 71.83 | 0.77 | 99.1% | 1.56 |
| Collatz | Tetanus | 74.08 | 73.37–74.41 | 72.95–77.85 | 73.37 | 72.59 | 0.77 | 99.1% | 1.47 |
| Fibonacci | Rust | 85.78 | 84.80–87.40 | 83.97–92.73 | 85.27 | 84.50 | 0.76 | 99.4% | 1.56 |
| Fibonacci | Tetanus | 68.70 | 67.91–69.90 | 66.81–116.16 | 68.17 | 67.13 | 0.76 | 99.2% | 1.47 |
| Sieve | Rust | 36.07 | 34.79–37.72 | 34.19–60.18 | 35.31 | 33.90 | 1.45 | 97.9% | 17.58 |
| Sieve | Tetanus | 36.05 | 34.94–37.06 | 33.73–42.87 | 35.29 | 33.77 | 1.57 | 97.8% | 17.48 |
| Strings | Rust | 36.70 | 36.26–36.96 | 35.74–39.51 | 36.20 | 35.51 | 0.57 | 98.6% | 1.58 |
| Strings | Tetanus | 14.09 | 13.75–14.27 | 13.40–14.52 | 13.59 | 13.07 | 0.53 | 96.7% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.994× | 0.941–1.026× | 12/24 |
| Collatz | 1.011× | 1.008–1.016× | 3/24 |
| Fibonacci | 0.802× | 0.787–0.812× | 23/24 |
| Sieve | 0.998× | 0.976–1.020× | 13/24 |
| Strings | 0.383× | 0.375–0.388× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 61.50 | 60.68–63.82 | 59.64–71.46 | 98.37 | 68.15 | 30.04 | 160.4% | 85.94 |
| Startup | Tetanus | 240.17 | 235.23–247.78 | 226.61–310.64 | 309.75 | 214.28 | 95.63 | 129.3% | 135.89 |
| Startup | Emit | 85.36 | 83.32–91.35 | 83.12–93.69 | 24.88 | 9.43 | 15.27 | 28.2% | 47.59 |
| Startup | Blood only | 204.18 | 202.01–210.05 | 198.90–231.08 | 295.51 | 213.79 | 81.46 | 145.1% | 134.30 |
| Collatz | Rust | 64.63 | 62.94–66.43 | 61.77–78.54 | 103.00 | 71.75 | 31.69 | 159.9% | 89.77 |
| Collatz | Tetanus | 232.46 | 224.24–234.03 | 221.10–258.97 | 301.91 | 210.54 | 92.47 | 133.6% | 131.60 |
| Collatz | Emit | 87.87 | 83.71–103.16 | 80.98–143.06 | 21.63 | 7.87 | 13.79 | 25.1% | 46.29 |
| Collatz | Blood only | 201.24 | 197.92–213.82 | 194.39–250.32 | 287.91 | 209.20 | 80.96 | 143.7% | 135.98 |
| Fibonacci | Rust | 60.08 | 59.05–61.53 | 57.24–68.22 | 94.49 | 65.53 | 28.88 | 157.7% | 85.50 |
| Fibonacci | Tetanus | 229.96 | 223.47–236.47 | 218.61–260.58 | 302.11 | 211.48 | 92.50 | 133.4% | 130.60 |
| Fibonacci | Emit | 83.18 | 81.52–85.84 | 78.13–99.66 | 21.24 | 7.51 | 13.72 | 25.5% | 46.18 |
| Fibonacci | Blood only | 210.27 | 199.51–212.32 | 195.64–220.67 | 285.42 | 201.77 | 81.77 | 137.9% | 133.67 |
| Sieve | Rust | 70.53 | 67.71–71.76 | 65.85–73.58 | 109.87 | 78.71 | 30.99 | 155.1% | 95.33 |
| Sieve | Tetanus | 249.09 | 230.17–277.73 | 219.62–396.65 | 306.92 | 214.41 | 94.94 | 124.9% | 131.45 |
| Sieve | Emit | 87.71 | 85.79–91.44 | 77.13–99.87 | 21.19 | 7.54 | 13.65 | 24.3% | 44.80 |
| Sieve | Blood only | 214.36 | 206.38–228.09 | 195.92–253.33 | 292.93 | 208.69 | 82.92 | 134.9% | 135.81 |
| Strings | Rust | 97.95 | 96.03–99.83 | 92.14–102.94 | 134.37 | 101.81 | 32.16 | 140.2% | 100.31 |
| Strings | Tetanus | 245.57 | 234.35–257.04 | 232.15–396.73 | 329.18 | 232.00 | 97.49 | 135.0% | 141.94 |
| Strings | Emit | 90.31 | 88.80–94.39 | 87.99–151.62 | 22.37 | 7.87 | 14.50 | 23.9% | 44.69 |
| Strings | Blood only | 219.74 | 214.39–226.06 | 211.20–264.06 | 320.70 | 234.49 | 85.83 | 146.1% | 141.44 |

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
| Startup | Rust | 13.74 | 4.53 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.03 | 4.28 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.18 | 286.30 | 1.09 | 182 | 0 | 0 | 17.5 | 0 |
| Collatz | Tetanus | 598.15 | 290.02 | 1.08 | 175 | 1 | 0 | 21 | 0 |
| Fibonacci | Rust | 1468.75 | 345.62 | 1.09 | 183 | 0 | 0 | 7 | 0 |
| Fibonacci | Tetanus | 1618.18 | 274.89 | 1.08 | 175 | 1 | 0 | 6.5 | 0 |
| Sieve | Rust | 465.48 | 141.57 | 17.08 | 1208 | 0 | 0 | 8.5 | 0 |
| Sieve | Tetanus | 462.54 | 138.31 | 17.05 | 1201 | 1 | 0 | 13.5 | 0 |
| Strings | Rust | 1011.45 | 143.21 | 1.09 | 184 | 0 | 0 | 7.5 | 0 |
| Strings | Tetanus | 286.52 | 54.27 | 1.08 | 180 | 1 | 0 | 4 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V04.md)
