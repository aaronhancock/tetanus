# Tetanus benchmark tables

Started 2026-12-30T22:29:36 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.67 | 1.54–1.75 | 1.43–1.91 | 1.21 | 0.65 | 0.57 | 73.2% | 1.56 |
| Startup | Tetanus | 1.60 | 1.53–1.74 | 1.48–2.05 | 1.18 | 0.61 | 0.56 | 73.6% | 1.52 |
| Collatz | Rust | 94.01 | 91.23–101.70 | 83.59–238.63 | 90.85 | 88.99 | 2.03 | 95.2% | 1.56 |
| Collatz | Tetanus | 94.23 | 87.39–100.91 | 81.56–118.88 | 87.84 | 85.78 | 1.98 | 94.8% | 1.47 |
| Fibonacci | Rust | 91.99 | 90.58–95.12 | 88.81–98.01 | 91.00 | 89.90 | 0.90 | 98.8% | 1.56 |
| Fibonacci | Tetanus | 72.41 | 71.32–73.89 | 69.43–82.00 | 71.46 | 70.17 | 1.02 | 98.7% | 1.47 |
| Sieve | Rust | 45.83 | 43.87–53.15 | 41.58–76.17 | 44.66 | 42.10 | 2.52 | 97.1% | 17.58 |
| Sieve | Tetanus | 47.41 | 43.90–51.34 | 40.41–80.83 | 45.65 | 42.54 | 2.59 | 96.8% | 17.48 |
| Strings | Rust | 40.86 | 39.84–42.54 | 37.88–50.93 | 38.95 | 37.32 | 1.51 | 96.1% | 1.59 |
| Strings | Tetanus | 15.11 | 14.59–15.59 | 14.00–19.19 | 14.14 | 13.02 | 1.03 | 93.6% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.001× | 0.896–1.074× | 12/24 |
| Collatz | 0.997× | 0.933–1.100× | 13/24 |
| Fibonacci | 0.786× | 0.763–0.811× | 24/24 |
| Sieve | 1.008× | 0.961–1.074× | 11/24 |
| Strings | 0.370× | 0.360–0.377× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 72.83 | 72.35–73.50 | 71.81–77.42 | 110.88 | 74.80 | 36.95 | 151.4% | 85.48 |
| Startup | Tetanus | 196.82 | 188.71–217.24 | 186.95–230.46 | 257.31 | 181.56 | 76.20 | 129.8% | 131.41 |
| Startup | Emit | 75.87 | 72.40–79.73 | 70.36–86.67 | 29.60 | 10.47 | 19.00 | 37.9% | 47.69 |
| Startup | Blood only | 257.53 | 243.32–261.75 | 235.54–286.04 | 355.40 | 254.65 | 102.16 | 139.9% | 134.12 |
| Collatz | Rust | 127.85 | 120.78–150.78 | 74.27–188.01 | 144.92 | 89.17 | 55.66 | 117.9% | 90.59 |
| Collatz | Tetanus | 274.76 | 255.37–290.72 | 177.54–340.12 | 313.90 | 209.57 | 107.08 | 116.2% | 128.98 |
| Collatz | Emit | 81.43 | 79.43–93.81 | 72.72–175.99 | 34.19 | 11.36 | 23.52 | 40.8% | 46.48 |
| Collatz | Blood only | 334.18 | 320.80–375.78 | 253.10–411.34 | 423.81 | 286.13 | 134.60 | 125.9% | 134.69 |
| Fibonacci | Rust | 69.91 | 68.31–75.18 | 60.50–99.31 | 107.19 | 69.94 | 37.10 | 152.7% | 85.66 |
| Fibonacci | Tetanus | 185.49 | 178.65–195.73 | 161.80–444.07 | 237.69 | 169.70 | 69.67 | 131.9% | 127.47 |
| Fibonacci | Emit | 70.42 | 67.92–74.25 | 65.18–79.72 | 24.57 | 8.26 | 16.12 | 33.5% | 46.30 |
| Fibonacci | Blood only | 228.87 | 220.06–247.24 | 210.99–364.63 | 323.54 | 230.53 | 91.59 | 141.1% | 131.88 |
| Sieve | Rust | 74.18 | 71.95–89.10 | 70.64–101.31 | 115.22 | 80.11 | 34.09 | 151.0% | 95.45 |
| Sieve | Tetanus | 166.30 | 156.54–184.55 | 150.83–311.41 | 217.05 | 154.43 | 66.18 | 133.6% | 126.67 |
| Sieve | Emit | 68.99 | 64.49–76.26 | 62.14–96.35 | 23.37 | 7.99 | 15.38 | 33.2% | 44.78 |
| Sieve | Blood only | 220.14 | 214.64–227.47 | 202.11–323.04 | 316.64 | 226.71 | 91.93 | 143.5% | 136.12 |
| Strings | Rust | 103.47 | 101.13–104.13 | 98.31–113.62 | 140.21 | 103.73 | 35.09 | 137.4% | 100.31 |
| Strings | Tetanus | 176.72 | 173.72–181.04 | 167.45–185.95 | 241.79 | 172.84 | 68.67 | 136.2% | 136.39 |
| Strings | Emit | 70.51 | 68.62–81.36 | 65.62–114.40 | 23.44 | 8.11 | 15.22 | 32.0% | 44.69 |
| Strings | Blood only | 248.14 | 229.38–260.49 | 216.69–289.47 | 342.81 | 247.05 | 96.37 | 141.5% | 141.75 |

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
| Startup | Rust | 13.76 | 5.95 | 1.09 | 182.5 | 0 | 0 | 4 | 0 |
| Startup | Tetanus | 13.17 | 6.39 | 1.09 | 180 | 1 | 0 | 4.5 | 0 |
| Collatz | Rust | 559.81 | 294.62 | 1.09 | 182 | 0 | 0 | 162 | 0 |
| Collatz | Tetanus | 600.38 | 297.84 | 1.08 | 175 | 1 | 0 | 138 | 0 |
| Fibonacci | Rust | 1469.86 | 359.27 | 1.09 | 183 | 0 | 0 | 71.5 | 0 |
| Fibonacci | Tetanus | 1618.88 | 278.97 | 1.08 | 175 | 1 | 0 | 72 | 0 |
| Sieve | Rust | 469.75 | 175.27 | 17.08 | 1208 | 0 | 0 | 143 | 0 |
| Sieve | Tetanus | 465.77 | 165.13 | 17.05 | 1201 | 1 | 0 | 165 | 0 |
| Strings | Rust | 1014.20 | 154.54 | 1.09 | 184 | 0 | 0 | 253.5 | 0 |
| Strings | Tetanus | 287.13 | 54.51 | 1.08 | 180 | 1 | 0 | 95 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V16.md)
