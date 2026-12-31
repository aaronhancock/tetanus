# Tetanus benchmark tables

Started 2026-12-30T23:55:35 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.56 | 1.51–1.60 | 1.41–1.71 | 1.12 | 0.61 | 0.51 | 72.2% | 1.58 |
| Startup | Tetanus | 1.54 | 1.51–1.62 | 1.42–1.67 | 1.11 | 0.58 | 0.53 | 71.7% | 1.53 |
| Collatz | Rust | 73.24 | 73.14–73.44 | 73.00–76.66 | 72.61 | 71.86 | 0.73 | 99.1% | 1.58 |
| Collatz | Tetanus | 74.25 | 74.09–74.70 | 73.88–114.97 | 73.62 | 72.80 | 0.78 | 99.2% | 1.48 |
| Fibonacci | Rust | 91.77 | 90.58–94.47 | 89.45–100.30 | 89.77 | 88.57 | 1.28 | 97.6% | 1.58 |
| Fibonacci | Tetanus | 71.54 | 70.83–73.17 | 70.04–73.89 | 70.00 | 68.75 | 1.17 | 98.1% | 1.48 |
| Sieve | Rust | 44.05 | 42.87–46.15 | 38.81–61.90 | 42.51 | 40.40 | 2.00 | 96.4% | 17.59 |
| Sieve | Tetanus | 44.73 | 43.03–45.94 | 40.83–82.45 | 42.97 | 40.69 | 2.10 | 96.8% | 17.52 |
| Strings | Rust | 48.27 | 44.56–52.90 | 41.80–64.18 | 43.87 | 42.59 | 1.44 | 92.1% | 1.61 |
| Strings | Tetanus | 17.63 | 16.81–18.80 | 15.31–20.13 | 15.85 | 14.57 | 1.25 | 89.9% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.995× | 0.961–1.030× | 13/24 |
| Collatz | 1.013× | 1.011–1.017× | 1/24 |
| Fibonacci | 0.777× | 0.759–0.790× | 24/24 |
| Sieve | 1.006× | 0.977–1.059× | 12/24 |
| Strings | 0.371× | 0.322–0.398× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 74.16 | 70.92–78.47 | 67.19–124.76 | 105.12 | 72.26 | 34.38 | 141.2% | 87.08 |
| Startup | Tetanus | 180.12 | 177.74–183.93 | 175.19–212.67 | 238.89 | 172.28 | 67.04 | 131.0% | 131.34 |
| Startup | Emit | 72.03 | 68.57–78.09 | 67.14–87.72 | 27.44 | 10.11 | 17.16 | 38.3% | 47.62 |
| Startup | Blood only | 229.89 | 223.56–245.75 | 208.23–313.66 | 319.87 | 230.95 | 89.67 | 135.8% | 134.10 |
| Collatz | Rust | 71.00 | 69.07–72.03 | 68.56–74.98 | 106.81 | 74.26 | 33.39 | 154.5% | 90.80 |
| Collatz | Tetanus | 175.48 | 171.93–179.78 | 167.86–199.08 | 225.51 | 162.49 | 63.04 | 124.7% | 128.25 |
| Collatz | Emit | 71.44 | 69.07–77.86 | 67.05–85.82 | 24.93 | 8.74 | 16.19 | 35.2% | 46.35 |
| Collatz | Blood only | 222.83 | 217.71–226.29 | 216.56–247.74 | 316.10 | 227.74 | 88.73 | 142.1% | 131.14 |
| Fibonacci | Rust | 74.56 | 71.45–76.37 | 68.79–77.14 | 105.51 | 71.11 | 35.98 | 148.1% | 86.52 |
| Fibonacci | Tetanus | 187.70 | 184.78–193.16 | 178.87–207.99 | 237.07 | 164.72 | 71.33 | 125.6% | 127.78 |
| Fibonacci | Emit | 77.60 | 76.72–83.40 | 71.52–142.73 | 25.24 | 8.59 | 16.64 | 31.9% | 46.26 |
| Fibonacci | Blood only | 234.24 | 233.58–243.71 | 226.07–270.23 | 331.53 | 237.74 | 94.56 | 139.8% | 134.12 |
| Sieve | Rust | 82.93 | 82.00–86.82 | 81.44–92.93 | 121.17 | 82.52 | 37.56 | 141.9% | 96.17 |
| Sieve | Tetanus | 180.13 | 174.73–185.07 | 169.48–203.52 | 231.31 | 162.03 | 70.06 | 128.3% | 126.95 |
| Sieve | Emit | 79.77 | 77.61–86.10 | 72.41–97.96 | 25.25 | 8.60 | 16.74 | 31.5% | 44.92 |
| Sieve | Blood only | 250.52 | 245.74–261.79 | 241.07–280.94 | 336.60 | 238.44 | 97.15 | 130.8% | 136.98 |
| Strings | Rust | 122.86 | 117.34–130.53 | 116.03–163.73 | 158.82 | 117.49 | 41.20 | 128.5% | 101.27 |
| Strings | Tetanus | 230.37 | 201.46–258.81 | 190.31–326.50 | 268.02 | 188.81 | 80.18 | 122.5% | 136.35 |
| Strings | Emit | 83.85 | 80.05–86.54 | 75.38–93.13 | 28.53 | 9.10 | 19.55 | 33.8% | 44.80 |
| Strings | Blood only | 284.68 | 268.48–304.81 | 247.62–395.57 | 377.16 | 268.63 | 107.41 | 132.4% | 142.27 |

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
| Startup | Rust | 13.77 | 5.73 | 1.09 | 183 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.09 | 5.23 | 1.09 | 181 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.00 | 286.56 | 1.09 | 183 | 0 | 0 | 4 | 0 |
| Collatz | Tetanus | 597.80 | 289.16 | 1.08 | 176 | 1 | 0 | 4 | 0 |
| Fibonacci | Rust | 1470.32 | 350.25 | 1.09 | 184 | 0 | 0 | 178.5 | 0 |
| Fibonacci | Tetanus | 1619.35 | 273.00 | 1.08 | 176 | 1 | 0 | 123 | 0 |
| Sieve | Rust | 468.98 | 173.08 | 17.08 | 1209 | 0 | 0 | 57.5 | 0 |
| Sieve | Tetanus | 465.36 | 165.40 | 17.06 | 1203 | 1 | 0 | 70 | 0 |
| Strings | Rust | 1014.27 | 176.91 | 1.09 | 185 | 0 | 0 | 179 | 0 |
| Strings | Tetanus | 288.04 | 60.23 | 1.08 | 181 | 1 | 0 | 45 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V19.md)
