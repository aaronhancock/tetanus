# Tetanus benchmark tables

Started 2026-12-30T23:30:40 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.70 | 1.59–1.92 | 1.56–2.95 | 1.20 | 0.63 | 0.56 | 70.3% | 1.58 |
| Startup | Tetanus | 1.72 | 1.65–1.85 | 1.55–2.19 | 1.22 | 0.61 | 0.60 | 70.7% | 1.53 |
| Collatz | Rust | 79.86 | 76.15–82.02 | 74.88–91.99 | 74.80 | 73.36 | 1.57 | 93.7% | 1.58 |
| Collatz | Tetanus | 80.77 | 78.03–83.94 | 75.72–92.21 | 76.28 | 74.52 | 1.75 | 94.7% | 1.48 |
| Fibonacci | Rust | 87.78 | 86.93–89.38 | 85.65–94.25 | 86.94 | 86.16 | 0.72 | 99.1% | 1.58 |
| Fibonacci | Tetanus | 70.03 | 69.21–71.05 | 68.38–78.71 | 69.05 | 68.14 | 0.76 | 98.6% | 1.48 |
| Sieve | Rust | 45.82 | 42.21–49.36 | 37.84–54.83 | 44.17 | 42.06 | 1.72 | 98.0% | 17.59 |
| Sieve | Tetanus | 43.95 | 41.98–45.75 | 36.45–55.41 | 43.09 | 41.01 | 1.75 | 98.0% | 17.52 |
| Strings | Rust | 37.70 | 37.22–38.40 | 36.66–39.46 | 37.10 | 36.33 | 0.70 | 98.4% | 1.61 |
| Strings | Tetanus | 14.40 | 14.28–14.76 | 14.08–14.96 | 13.79 | 13.12 | 0.69 | 96.1% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.989× | 0.887–1.081× | 13/24 |
| Collatz | 1.011× | 0.997–1.023× | 8/24 |
| Fibonacci | 0.790× | 0.780–0.812× | 24/24 |
| Sieve | 0.984× | 0.919–1.036× | 13/24 |
| Strings | 0.382× | 0.376–0.390× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 74.77 | 71.18–76.14 | 69.05–78.98 | 109.27 | 74.02 | 35.30 | 148.6% | 87.02 |
| Startup | Tetanus | 206.94 | 186.16–222.36 | 180.23–249.08 | 247.44 | 176.30 | 72.53 | 122.6% | 131.46 |
| Startup | Emit | 93.81 | 87.84–101.32 | 81.96–121.53 | 28.76 | 10.69 | 18.17 | 30.7% | 47.70 |
| Startup | Blood only | 271.03 | 248.43–305.50 | 233.90–342.72 | 335.12 | 239.58 | 94.91 | 125.8% | 133.87 |
| Collatz | Rust | 84.57 | 82.76–94.30 | 81.91–214.43 | 117.63 | 80.01 | 38.25 | 137.4% | 90.47 |
| Collatz | Tetanus | 231.06 | 225.68–246.89 | 201.76–271.52 | 258.43 | 176.73 | 80.46 | 112.6% | 128.59 |
| Collatz | Emit | 98.99 | 86.57–111.76 | 80.85–138.74 | 28.32 | 9.89 | 18.70 | 32.0% | 46.56 |
| Collatz | Blood only | 285.43 | 267.87–300.57 | 254.58–310.55 | 340.10 | 242.65 | 101.74 | 117.8% | 133.44 |
| Fibonacci | Rust | 72.68 | 71.98–78.57 | 71.03–179.34 | 107.15 | 72.30 | 35.56 | 144.6% | 86.46 |
| Fibonacci | Tetanus | 187.10 | 184.66–197.65 | 182.24–200.76 | 239.33 | 169.88 | 69.53 | 125.9% | 127.41 |
| Fibonacci | Emit | 70.60 | 61.85–74.69 | 52.51–78.84 | 25.04 | 8.79 | 16.39 | 35.7% | 46.41 |
| Fibonacci | Blood only | 246.30 | 234.48–254.19 | 222.82–267.71 | 327.92 | 234.29 | 94.44 | 134.9% | 131.37 |
| Sieve | Rust | 78.82 | 77.24–80.79 | 74.67–98.49 | 114.63 | 79.58 | 35.36 | 146.1% | 96.52 |
| Sieve | Tetanus | 169.51 | 166.57–170.43 | 163.01–218.42 | 223.35 | 158.25 | 64.00 | 130.5% | 126.79 |
| Sieve | Emit | 67.85 | 66.85–70.75 | 65.69–83.57 | 23.62 | 8.21 | 15.41 | 34.9% | 44.85 |
| Sieve | Blood only | 221.40 | 215.35–229.42 | 211.64–231.55 | 311.93 | 224.53 | 89.03 | 144.3% | 138.08 |
| Strings | Rust | 106.85 | 104.79–113.12 | 102.89–123.00 | 142.67 | 107.36 | 35.85 | 133.9% | 101.41 |
| Strings | Tetanus | 188.18 | 178.80–212.56 | 172.21–236.23 | 248.29 | 177.85 | 69.91 | 130.9% | 136.09 |
| Strings | Emit | 80.21 | 75.03–88.60 | 69.07–138.16 | 24.30 | 8.42 | 15.92 | 31.0% | 44.80 |
| Strings | Blood only | 245.18 | 232.67–270.98 | 220.72–332.18 | 339.13 | 244.65 | 93.90 | 137.4% | 142.48 |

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
| Startup | Rust | 13.72 | 5.69 | 1.09 | 184 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.10 | 5.81 | 1.09 | 181 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 561.60 | 290.50 | 1.09 | 183 | 0 | 0 | 313 | 0 |
| Collatz | Tetanus | 599.75 | 291.84 | 1.08 | 176 | 1 | 0 | 362 | 0 |
| Fibonacci | Rust | 1468.90 | 349.56 | 1.09 | 184 | 0 | 0 | 16 | 0 |
| Fibonacci | Tetanus | 1618.30 | 276.32 | 1.08 | 176 | 1 | 0 | 16.5 | 0 |
| Sieve | Rust | 466.16 | 169.76 | 17.08 | 1209 | 0 | 0 | 12.5 | 0 |
| Sieve | Tetanus | 464.23 | 176.88 | 17.06 | 1203 | 1 | 0 | 8 | 0 |
| Strings | Rust | 1011.34 | 146.08 | 1.09 | 185 | 0 | 0 | 5 | 0 |
| Strings | Tetanus | 286.55 | 54.55 | 1.08 | 181 | 1 | 0 | 4 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V18.md)
