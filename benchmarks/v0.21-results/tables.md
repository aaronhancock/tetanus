# Tetanus benchmark tables

Started 2026-12-31T02:06:29 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.61 | 1.50–1.78 | 1.30–2.40 | 1.20 | 0.63 | 0.55 | 72.8% | 1.55 |
| Startup | Tetanus | 1.58 | 1.41–1.69 | 1.29–1.98 | 1.12 | 0.59 | 0.53 | 72.4% | 1.50 |
| Collatz | Rust | 83.48 | 82.63–85.64 | 77.50–98.72 | 80.48 | 78.26 | 2.17 | 96.7% | 1.55 |
| Collatz | Tetanus | 83.63 | 82.45–87.09 | 79.87–92.63 | 80.63 | 78.69 | 2.19 | 96.5% | 1.47 |
| Fibonacci | Rust | 94.30 | 92.58–101.80 | 89.37–119.79 | 92.89 | 91.57 | 1.09 | 98.7% | 1.55 |
| Fibonacci | Tetanus | 72.49 | 71.88–74.22 | 71.00–84.95 | 71.56 | 70.67 | 0.95 | 98.8% | 1.47 |
| Sieve | Rust | 53.91 | 50.40–59.75 | 47.07–71.92 | 52.25 | 49.38 | 2.68 | 96.7% | 17.56 |
| Sieve | Tetanus | 55.08 | 50.35–63.30 | 46.61–83.68 | 53.23 | 50.50 | 2.73 | 96.3% | 17.48 |
| Strings | Rust | 45.47 | 43.27–47.28 | 40.49–67.64 | 43.72 | 42.05 | 1.42 | 96.6% | 1.59 |
| Strings | Tetanus | 16.23 | 15.71–16.56 | 15.12–20.83 | 15.34 | 13.98 | 1.15 | 94.2% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.949× | 0.837–1.056× | 14/24 |
| Collatz | 1.004× | 0.984–1.030× | 11/24 |
| Fibonacci | 0.771× | 0.755–0.789× | 24/24 |
| Sieve | 1.035× | 0.941–1.146× | 11/24 |
| Strings | 0.365× | 0.348–0.377× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 78.78 | 75.51–83.50 | 74.63–85.48 | 116.84 | 78.04 | 38.03 | 145.0% | 85.85 |
| Startup | Tetanus | 219.97 | 194.74–225.55 | 191.29–247.71 | 265.85 | 187.30 | 78.03 | 124.0% | 131.77 |
| Startup | Emit | 71.92 | 69.87–74.73 | 68.20–77.76 | 28.98 | 10.83 | 18.31 | 41.3% | 47.65 |
| Startup | Blood only | 254.14 | 250.01–262.15 | 236.07–296.56 | 357.87 | 255.63 | 101.07 | 141.1% | 134.69 |
| Collatz | Rust | 86.31 | 83.65–90.81 | 83.18–98.24 | 122.44 | 81.40 | 39.66 | 139.9% | 89.38 |
| Collatz | Tetanus | 210.21 | 201.42–213.75 | 198.80–245.49 | 261.01 | 184.93 | 76.49 | 125.5% | 128.54 |
| Collatz | Emit | 74.79 | 73.49–76.03 | 70.18–79.74 | 31.67 | 10.61 | 21.07 | 41.6% | 46.51 |
| Collatz | Blood only | 267.84 | 262.74–297.15 | 249.51–335.94 | 361.34 | 256.34 | 105.90 | 131.4% | 137.54 |
| Fibonacci | Rust | 78.48 | 77.04–78.97 | 67.11–96.98 | 113.46 | 74.33 | 38.61 | 145.3% | 85.48 |
| Fibonacci | Tetanus | 208.21 | 191.95–225.82 | 174.41–228.79 | 259.06 | 182.73 | 77.48 | 124.4% | 128.23 |
| Fibonacci | Emit | 71.57 | 69.66–74.69 | 66.20–76.22 | 27.75 | 9.31 | 18.53 | 39.8% | 46.41 |
| Fibonacci | Blood only | 275.79 | 243.38–280.64 | 225.90–288.13 | 367.68 | 257.19 | 108.58 | 134.6% | 137.85 |
| Sieve | Rust | 91.67 | 90.25–95.94 | 79.94–103.57 | 130.79 | 89.95 | 40.14 | 141.1% | 95.47 |
| Sieve | Tetanus | 196.35 | 190.71–204.08 | 175.74–223.92 | 249.02 | 173.50 | 75.33 | 125.5% | 127.26 |
| Sieve | Emit | 77.49 | 75.99–82.50 | 72.79–83.29 | 30.13 | 9.75 | 20.16 | 37.3% | 45.14 |
| Sieve | Blood only | 267.78 | 263.18–276.99 | 252.92–287.26 | 355.27 | 253.65 | 105.88 | 132.0% | 137.27 |
| Strings | Rust | 131.80 | 124.91–140.75 | 124.13–152.52 | 169.59 | 125.37 | 43.50 | 128.0% | 99.48 |
| Strings | Tetanus | 224.46 | 206.83–230.33 | 202.38–237.10 | 278.67 | 195.60 | 81.29 | 127.1% | 136.85 |
| Strings | Emit | 84.02 | 78.78–89.77 | 75.33–93.22 | 30.03 | 9.34 | 20.95 | 38.7% | 44.94 |
| Strings | Blood only | 292.18 | 285.06–316.50 | 276.89–343.55 | 396.45 | 283.88 | 113.43 | 132.3% | 140.50 |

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
| Startup | Rust | 13.80 | 5.36 | 1.09 | 181 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.11 | 5.27 | 1.09 | 179 | 1 | 0 | 3.5 | 0 |
| Collatz | Rust | 565.46 | 298.97 | 1.10 | 181 | 0 | 0 | 501.5 | 0 |
| Collatz | Tetanus | 605.39 | 300.69 | 1.09 | 175 | 1 | 0 | 506 | 0 |
| Fibonacci | Rust | 1472.17 | 383.71 | 1.09 | 182 | 0 | 0 | 87 | 0 |
| Fibonacci | Tetanus | 1621.59 | 299.23 | 1.09 | 175 | 1 | 0 | 48 | 0 |
| Sieve | Rust | 469.30 | 188.40 | 17.08 | 1207 | 0 | 0 | 223.5 | 0 |
| Sieve | Tetanus | 466.02 | 183.64 | 17.06 | 1201 | 1 | 0 | 237.5 | 0 |
| Strings | Rust | 1013.96 | 155.58 | 1.11 | 185 | 0 | 0 | 218 | 0 |
| Strings | Tetanus | 287.29 | 55.06 | 1.11 | 181 | 1 | 0 | 84.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V21.md)
