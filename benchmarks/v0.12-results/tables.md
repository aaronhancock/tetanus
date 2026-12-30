# Tetanus benchmark tables

Started 2026-12-30T20:43:22 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.43 | 1.37–1.47 | 1.23–1.57 | 1.04 | 0.57 | 0.45 | 73.0% | 1.56 |
| Startup | Tetanus | 1.39 | 1.35–1.52 | 1.31–1.97 | 1.00 | 0.53 | 0.47 | 71.9% | 1.52 |
| Collatz | Rust | 73.07 | 72.23–74.07 | 71.23–75.82 | 72.19 | 71.49 | 0.77 | 99.0% | 1.56 |
| Collatz | Tetanus | 73.80 | 73.17–74.55 | 72.60–78.35 | 73.10 | 72.25 | 0.78 | 98.9% | 1.47 |
| Fibonacci | Rust | 87.78 | 86.56–89.29 | 84.92–105.89 | 86.89 | 86.12 | 0.72 | 99.1% | 1.56 |
| Fibonacci | Tetanus | 69.98 | 69.06–70.71 | 67.81–73.16 | 68.97 | 68.14 | 0.74 | 98.8% | 1.47 |
| Sieve | Rust | 51.75 | 43.42–63.04 | 37.45–78.46 | 48.39 | 45.87 | 2.59 | 96.1% | 17.58 |
| Sieve | Tetanus | 47.84 | 39.89–58.43 | 36.71–84.00 | 46.58 | 44.33 | 2.31 | 96.4% | 17.48 |
| Strings | Rust | 37.43 | 36.70–37.85 | 36.19–39.45 | 36.76 | 35.99 | 0.68 | 98.3% | 1.58 |
| Strings | Tetanus | 14.11 | 13.92–14.31 | 13.56–16.70 | 13.54 | 12.90 | 0.62 | 96.2% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.988× | 0.936–1.065× | 14/24 |
| Collatz | 1.012× | 1.003–1.017× | 4/24 |
| Fibonacci | 0.797× | 0.784–0.802× | 24/24 |
| Sieve | 0.955× | 0.885–0.991× | 19/24 |
| Strings | 0.377× | 0.371–0.386× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 67.98 | 64.40–71.24 | 63.17–75.39 | 109.30 | 74.03 | 33.55 | 160.4% | 85.98 |
| Startup | Tetanus | 182.57 | 177.23–192.15 | 174.28–249.64 | 227.26 | 160.05 | 66.05 | 123.8% | 131.34 |
| Startup | Emit | 102.52 | 84.43–115.13 | 69.15–117.39 | 27.09 | 9.96 | 17.03 | 25.9% | 47.56 |
| Startup | Blood only | 238.16 | 232.51–245.29 | 224.90–263.51 | 309.23 | 220.81 | 86.27 | 130.2% | 134.11 |
| Collatz | Rust | 70.11 | 68.69–73.13 | 66.50–105.26 | 109.70 | 74.45 | 34.58 | 157.4% | 89.44 |
| Collatz | Tetanus | 187.02 | 174.09–197.44 | 162.11–219.85 | 227.35 | 157.71 | 69.64 | 124.0% | 128.10 |
| Collatz | Emit | 87.46 | 76.81–102.93 | 69.02–122.62 | 23.42 | 8.38 | 15.01 | 26.6% | 46.30 |
| Collatz | Blood only | 243.83 | 222.91–257.79 | 211.39–332.96 | 310.04 | 218.71 | 91.60 | 125.5% | 135.82 |
| Fibonacci | Rust | 64.25 | 63.48–65.53 | 61.54–67.19 | 104.84 | 73.34 | 32.33 | 164.0% | 85.51 |
| Fibonacci | Tetanus | 177.17 | 173.80–184.64 | 170.51–266.80 | 238.34 | 164.73 | 72.40 | 133.5% | 127.65 |
| Fibonacci | Emit | 71.48 | 68.99–78.79 | 63.57–84.95 | 22.58 | 8.01 | 14.53 | 31.7% | 46.23 |
| Fibonacci | Blood only | 214.71 | 208.16–218.86 | 199.83–231.50 | 311.56 | 222.70 | 88.78 | 143.8% | 135.81 |
| Sieve | Rust | 98.22 | 95.56–122.77 | 86.07–142.71 | 129.24 | 84.54 | 43.80 | 127.9% | 95.16 |
| Sieve | Tetanus | 208.26 | 197.18–213.50 | 185.05–395.65 | 252.80 | 173.73 | 80.13 | 120.9% | 127.10 |
| Sieve | Emit | 89.31 | 84.42–95.10 | 76.16–103.65 | 30.14 | 9.17 | 21.14 | 34.5% | 44.84 |
| Sieve | Blood only | 275.98 | 263.32–355.56 | 233.65–452.50 | 360.43 | 253.70 | 111.20 | 130.1% | 135.11 |
| Strings | Rust | 103.34 | 101.24–108.48 | 98.31–110.33 | 143.04 | 109.35 | 35.87 | 140.2% | 100.33 |
| Strings | Tetanus | 165.10 | 162.92–176.40 | 160.90–201.16 | 226.78 | 164.12 | 62.70 | 136.7% | 136.08 |
| Strings | Emit | 77.83 | 72.34–81.77 | 66.40–96.21 | 23.32 | 8.32 | 14.95 | 32.1% | 44.66 |
| Strings | Blood only | 229.13 | 224.81–233.35 | 214.73–400.04 | 327.23 | 237.44 | 89.17 | 142.4% | 141.81 |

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
| Startup | Rust | 13.79 | 5.28 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.06 | 5.18 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.45 | 286.39 | 1.09 | 182 | 0 | 0 | 30.5 | 0 |
| Collatz | Tetanus | 598.35 | 289.71 | 1.08 | 175 | 1 | 0 | 39.5 | 0 |
| Fibonacci | Rust | 1477.90 | 423.38 | 1.09 | 183 | 0 | 0 | 30.5 | 0 |
| Fibonacci | Tetanus | 1625.86 | 336.40 | 1.08 | 175 | 1 | 0 | 31 | 0 |
| Sieve | Rust | 469.07 | 233.53 | 17.08 | 1208 | 0 | 0 | 137 | 0 |
| Sieve | Tetanus | 467.26 | 248.82 | 17.05 | 1201 | 1 | 0 | 160.5 | 0 |
| Strings | Rust | 1011.48 | 144.63 | 1.09 | 184 | 0 | 0 | 18.5 | 0 |
| Strings | Tetanus | 286.49 | 54.42 | 1.08 | 180 | 1 | 0 | 7 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V12.md)
