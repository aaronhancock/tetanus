# Tetanus benchmark tables

Started 2026-12-30T16:55:02 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.23 | 1.19–1.32 | 1.14–1.84 | 0.90 | 0.52 | 0.39 | 73.4% | 1.56 |
| Startup | Tetanus | 1.24 | 1.21–1.36 | 1.13–1.62 | 0.91 | 0.49 | 0.43 | 73.2% | 1.52 |
| Collatz | Rust | 73.53 | 73.33–73.97 | 72.09–91.67 | 72.82 | 71.98 | 0.86 | 99.0% | 1.56 |
| Collatz | Tetanus | 74.32 | 74.14–74.56 | 72.81–80.67 | 73.63 | 72.70 | 0.94 | 99.1% | 1.47 |
| Fibonacci | Rust | 88.01 | 86.11–89.07 | 84.69–91.38 | 87.39 | 86.35 | 0.97 | 99.3% | 1.56 |
| Fibonacci | Tetanus | 68.78 | 67.68–69.53 | 66.89–88.42 | 68.18 | 67.42 | 0.96 | 99.2% | 1.47 |
| Sieve | Rust | 37.43 | 37.03–38.22 | 36.30–68.72 | 36.61 | 35.17 | 1.42 | 98.1% | 17.58 |
| Sieve | Tetanus | 36.86 | 36.29–37.30 | 35.36–40.89 | 36.16 | 34.76 | 1.43 | 98.1% | 17.48 |
| Strings | Rust | 39.82 | 38.25–41.90 | 37.02–47.53 | 38.51 | 37.08 | 1.27 | 95.9% | 1.59 |
| Strings | Tetanus | 14.53 | 14.28–15.51 | 13.87–22.65 | 13.68 | 12.88 | 0.96 | 94.7% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.010× | 0.967–1.094× | 11/24 |
| Collatz | 1.013× | 1.008–1.017× | 4/24 |
| Fibonacci | 0.787× | 0.774–0.798× | 24/24 |
| Sieve | 0.980× | 0.971–0.995× | 19/24 |
| Strings | 0.373× | 0.358–0.385× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 64.77 | 63.59–66.41 | 63.05–68.87 | 105.40 | 72.59 | 31.84 | 158.4% | 86.00 |
| Startup | Tetanus | 257.48 | 245.60–291.49 | 228.95–307.35 | 325.20 | 224.81 | 99.12 | 125.8% | 134.44 |
| Startup | Emit | 99.21 | 90.48–107.22 | 81.02–144.01 | 24.88 | 9.47 | 15.37 | 25.4% | 47.52 |
| Startup | Blood only | 227.31 | 224.05–233.31 | 219.68–283.38 | 309.49 | 224.14 | 85.67 | 136.1% | 134.37 |
| Collatz | Rust | 68.03 | 66.29–69.05 | 63.88–71.55 | 104.78 | 71.47 | 33.57 | 156.4% | 89.76 |
| Collatz | Tetanus | 263.36 | 251.26–266.99 | 243.57–270.83 | 314.66 | 216.66 | 97.89 | 119.1% | 136.28 |
| Collatz | Emit | 102.64 | 96.52–107.57 | 81.24–110.75 | 22.73 | 8.23 | 14.51 | 22.6% | 46.28 |
| Collatz | Blood only | 226.65 | 223.77–237.93 | 219.97–275.63 | 300.50 | 214.07 | 85.91 | 130.2% | 136.45 |
| Fibonacci | Rust | 59.53 | 59.20–60.96 | 58.30–63.58 | 99.59 | 68.88 | 29.97 | 165.8% | 85.52 |
| Fibonacci | Tetanus | 230.51 | 227.81–254.70 | 220.69–259.97 | 308.33 | 215.09 | 94.40 | 132.4% | 130.74 |
| Fibonacci | Emit | 81.03 | 80.22–83.09 | 79.41–90.44 | 22.18 | 7.82 | 14.36 | 26.4% | 46.23 |
| Fibonacci | Blood only | 202.69 | 200.63–206.36 | 197.32–243.04 | 295.84 | 211.68 | 84.79 | 146.1% | 136.56 |
| Sieve | Rust | 69.97 | 68.89–71.50 | 68.17–76.99 | 110.62 | 78.36 | 32.30 | 159.0% | 95.39 |
| Sieve | Tetanus | 246.19 | 233.60–257.77 | 231.20–270.70 | 316.13 | 218.92 | 98.86 | 127.1% | 133.50 |
| Sieve | Emit | 88.52 | 86.66–89.75 | 82.36–101.29 | 21.88 | 7.76 | 14.12 | 25.0% | 44.79 |
| Sieve | Blood only | 215.19 | 209.94–223.93 | 208.56–251.74 | 303.19 | 215.38 | 86.36 | 139.3% | 130.71 |
| Strings | Rust | 99.01 | 94.56–102.87 | 93.05–118.63 | 142.21 | 108.71 | 34.37 | 142.4% | 100.28 |
| Strings | Tetanus | 253.16 | 242.68–280.63 | 236.39–338.99 | 340.83 | 238.08 | 101.95 | 134.1% | 140.91 |
| Strings | Emit | 95.65 | 87.09–104.96 | 80.64–158.92 | 23.09 | 8.23 | 14.78 | 25.4% | 44.69 |
| Strings | Blood only | 218.97 | 213.85–224.74 | 210.56–239.49 | 316.17 | 229.07 | 87.52 | 144.8% | 141.59 |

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
| Startup | Rust | 13.71 | 4.34 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.04 | 4.30 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.18 | 287.15 | 1.09 | 182 | 0 | 0 | 27 | 0 |
| Collatz | Tetanus | 598.22 | 290.12 | 1.08 | 175 | 1 | 0 | 19 | 0 |
| Fibonacci | Rust | 1469.00 | 348.54 | 1.09 | 183 | 0 | 0 | 14.5 | 0 |
| Fibonacci | Tetanus | 1618.61 | 269.25 | 1.08 | 175 | 1 | 0 | 11.5 | 0 |
| Sieve | Rust | 468.85 | 150.47 | 17.08 | 1208 | 0 | 0 | 10.5 | 0 |
| Sieve | Tetanus | 465.80 | 151.30 | 17.05 | 1201 | 1 | 0 | 12 | 0 |
| Strings | Rust | 1012.28 | 145.22 | 1.09 | 184 | 0 | 0 | 140.5 | 0 |
| Strings | Tetanus | 286.71 | 53.47 | 1.08 | 180 | 1 | 0 | 40.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V05.md)
