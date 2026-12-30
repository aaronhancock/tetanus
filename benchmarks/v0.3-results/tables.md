# Tetanus benchmark tables

Started 2026-12-30T05:45:15 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.32 | 1.28–1.41 | 1.25–1.59 | 0.95 | 0.55 | 0.41 | 72.2% | 1.56 |
| Startup | Tetanus | 1.32 | 1.29–1.37 | 1.23–1.60 | 0.95 | 0.50 | 0.44 | 71.2% | 1.50 |
| Collatz | Rust | 71.46 | 71.21–71.99 | 70.96–73.00 | 70.83 | 70.25 | 0.58 | 99.2% | 1.56 |
| Collatz | Tetanus | 72.30 | 72.00–72.74 | 71.80–74.15 | 71.72 | 71.05 | 0.60 | 99.2% | 1.45 |
| Fibonacci | Rust | 88.23 | 86.57–91.32 | 84.14–97.27 | 87.12 | 86.16 | 0.91 | 99.2% | 1.56 |
| Fibonacci | Tetanus | 68.83 | 68.20–70.41 | 66.83–77.29 | 68.09 | 67.23 | 0.86 | 99.1% | 1.47 |
| Sieve | Rust | 34.65 | 34.33–35.05 | 33.57–49.73 | 33.96 | 32.58 | 1.34 | 98.0% | 17.58 |
| Sieve | Tetanus | 34.25 | 33.87–34.66 | 33.40–40.85 | 33.58 | 32.22 | 1.34 | 98.0% | 17.50 |
| Strings | Rust | 35.69 | 35.43–36.32 | 34.67–38.59 | 35.25 | 34.66 | 0.58 | 98.9% | 1.59 |
| Strings | Tetanus | 14.06 | 13.92–14.22 | 13.58–14.61 | 13.61 | 13.10 | 0.50 | 97.0% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.990× | 0.952–1.023× | 14/24 |
| Collatz | 1.011× | 1.008–1.015× | 2/24 |
| Fibonacci | 0.789× | 0.760–0.801× | 24/24 |
| Sieve | 0.986× | 0.976–1.001× | 16/24 |
| Strings | 0.390× | 0.384–0.399× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 62.47 | 61.82–64.18 | 61.20–69.50 | 105.12 | 72.44 | 31.08 | 164.2% | 85.99 |
| Startup | Tetanus | 240.82 | 236.63–249.48 | 229.89–255.14 | 320.58 | 222.62 | 95.06 | 132.7% | 134.47 |
| Startup | Emit | 90.59 | 86.18–95.02 | 78.34–101.58 | 24.22 | 9.18 | 15.04 | 26.8% | 47.58 |
| Startup | Blood only | 220.51 | 208.46–236.70 | 208.15–285.35 | 305.05 | 218.90 | 86.07 | 142.4% | 134.86 |
| Collatz | Rust | 65.33 | 64.58–69.77 | 61.94–75.48 | 108.22 | 73.80 | 32.42 | 159.1% | 89.78 |
| Collatz | Tetanus | 240.28 | 235.89–247.95 | 231.96–260.27 | 315.49 | 216.04 | 99.09 | 131.5% | 137.81 |
| Collatz | Emit | 89.06 | 86.34–102.92 | 85.03–109.34 | 22.35 | 8.28 | 14.14 | 25.1% | 46.39 |
| Collatz | Blood only | 216.68 | 209.41–224.28 | 201.10–240.02 | 297.61 | 215.18 | 84.89 | 137.5% | 134.38 |
| Fibonacci | Rust | 61.48 | 60.38–62.83 | 60.20–65.45 | 105.68 | 75.22 | 30.54 | 171.7% | 85.50 |
| Fibonacci | Tetanus | 249.19 | 237.06–269.38 | 225.47–350.40 | 313.33 | 216.94 | 96.36 | 126.1% | 135.05 |
| Fibonacci | Emit | 93.21 | 91.98–95.49 | 88.13–107.06 | 21.95 | 7.89 | 14.05 | 23.6% | 46.20 |
| Fibonacci | Blood only | 215.52 | 208.09–233.55 | 202.24–292.98 | 302.47 | 217.84 | 85.16 | 142.0% | 132.90 |
| Sieve | Rust | 69.05 | 67.69–70.77 | 66.09–78.34 | 114.08 | 83.82 | 30.54 | 161.4% | 95.32 |
| Sieve | Tetanus | 225.08 | 223.00–231.65 | 217.10–309.66 | 305.92 | 214.30 | 92.22 | 135.3% | 138.23 |
| Sieve | Emit | 85.70 | 84.85–87.14 | 81.64–90.97 | 21.05 | 7.57 | 13.44 | 24.5% | 44.81 |
| Sieve | Blood only | 202.23 | 197.50–207.60 | 195.75–217.93 | 294.77 | 214.39 | 80.67 | 145.6% | 132.52 |
| Strings | Rust | 94.13 | 93.13–95.39 | 91.76–96.19 | 138.00 | 106.85 | 30.71 | 145.7% | 100.32 |
| Strings | Tetanus | 235.49 | 232.45–240.22 | 227.94–241.10 | 325.81 | 233.11 | 93.41 | 139.4% | 142.84 |
| Strings | Emit | 84.82 | 83.93–87.99 | 80.68–102.16 | 22.80 | 8.31 | 14.46 | 26.7% | 44.69 |
| Strings | Blood only | 209.82 | 207.94–214.11 | 206.50–232.82 | 312.69 | 230.91 | 83.16 | 149.5% | 142.79 |

## File sizes in bytes

File size change compares the original executables. Stripped sizes come from copies processed with the system strip tool. Code is the Mach-O __text section when available.

| Workload | .rs | .blood | Rust | Tetanus | Rust stripped | Tetanus stripped | Rust code | Tetanus code | File size change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | 345 | 1,057 | 441,400 | 152,324 | 336,264 | 152,344 | 215,592 | 98,192 | -65.5% |
| Collatz | 347 | 702 | 441,320 | 152,308 | 336,232 | 152,312 | 215,636 | 92,880 | -65.5% |
| Fibonacci | 161 | 497 | 441,176 | 152,308 | 336,184 | 152,312 | 215,492 | 92,816 | -65.5% |
| Sieve | 371 | 732 | 441,144 | 152,420 | 336,184 | 152,424 | 215,836 | 100,240 | -65.4% |
| Strings | 331 | 938 | 442,424 | 168,868 | 336,264 | 168,888 | 217,744 | 112,144 | -61.8% |

## Native process counters

On macOS the first three columns after Path come from four additional time -l launches per side. An em dash marks an unavailable counter. The other columns use the main run samples.

| Program | Path | M instructions | M cycles | Footprint (MiB) | Reclaims | Page faults | Voluntary switches | Involuntary switches | Swaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 13.68 | 4.47 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.04 | 4.61 | 1.08 | 179 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 557.83 | 284.98 | 1.09 | 182 | 0 | 0 | 8.5 | 0 |
| Collatz | Tetanus | 597.71 | 289.13 | 1.06 | 174 | 1 | 0 | 7.5 | 0 |
| Fibonacci | Rust | 1468.88 | 350.23 | 1.09 | 183 | 0 | 0 | 11.5 | 0 |
| Fibonacci | Tetanus | 1618.18 | 275.82 | 1.08 | 175 | 1 | 0 | 13 | 0 |
| Sieve | Rust | 469.54 | 149.66 | 17.08 | 1208 | 0 | 0 | 6 | 0 |
| Sieve | Tetanus | 464.01 | 157.82 | 17.06 | 1202 | 1 | 0 | 6 | 0 |
| Strings | Rust | 1011.39 | 142.97 | 1.08 | 185 | 0 | 0 | 4 | 0 |
| Strings | Tetanus | 299.01 | 55.77 | 1.08 | 180 | 1 | 0 | 4 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V03.md)
