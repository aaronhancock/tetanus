# Tetanus benchmark tables

Started 2026-12-30T18:22:34 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.24 | 1.18–1.26 | 1.12–1.53 | 0.89 | 0.52 | 0.38 | 73.9% | 1.56 |
| Startup | Tetanus | 1.26 | 1.20–1.29 | 1.16–1.43 | 0.91 | 0.49 | 0.42 | 73.1% | 1.52 |
| Collatz | Rust | 72.82 | 72.02–75.17 | 71.31–78.88 | 71.96 | 70.87 | 1.14 | 98.9% | 1.56 |
| Collatz | Tetanus | 73.34 | 72.71–76.00 | 72.54–135.37 | 72.71 | 71.45 | 1.20 | 99.1% | 1.47 |
| Fibonacci | Rust | 88.52 | 87.57–90.65 | 85.43–92.98 | 87.82 | 86.60 | 1.19 | 99.2% | 1.56 |
| Fibonacci | Tetanus | 69.06 | 68.50–70.00 | 67.08–72.91 | 68.41 | 67.29 | 1.09 | 99.1% | 1.47 |
| Sieve | Rust | 42.01 | 40.17–44.58 | 36.74–63.48 | 40.81 | 38.65 | 2.10 | 97.3% | 17.58 |
| Sieve | Tetanus | 40.41 | 38.96–44.09 | 35.86–51.82 | 39.40 | 37.49 | 1.92 | 97.5% | 17.48 |
| Strings | Rust | 37.22 | 36.92–37.60 | 35.78–40.14 | 36.40 | 35.55 | 0.91 | 98.1% | 1.59 |
| Strings | Tetanus | 14.17 | 14.00–14.40 | 13.73–14.88 | 13.58 | 12.81 | 0.73 | 95.7% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.019× | 1.001–1.057× | 6/24 |
| Collatz | 1.011× | 1.005–1.017× | 4/24 |
| Fibonacci | 0.780× | 0.768–0.789× | 24/24 |
| Sieve | 0.965× | 0.928–1.026× | 14/24 |
| Strings | 0.381× | 0.375–0.384× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 73.35 | 67.12–81.05 | 61.83–96.71 | 113.92 | 75.93 | 38.46 | 155.7% | 85.95 |
| Startup | Tetanus | 192.40 | 169.79–201.13 | 160.44–242.71 | 239.18 | 166.77 | 72.15 | 134.6% | 131.38 |
| Startup | Emit | 73.30 | 71.59–76.01 | 69.75–94.84 | 26.13 | 9.54 | 16.56 | 35.7% | 47.54 |
| Startup | Blood only | 218.89 | 213.81–228.58 | 208.78–274.34 | 320.25 | 230.29 | 89.58 | 145.4% | 133.56 |
| Collatz | Rust | 76.10 | 72.42–86.38 | 68.19–123.80 | 115.34 | 76.84 | 39.20 | 151.8% | 89.66 |
| Collatz | Tetanus | 214.39 | 185.46–233.78 | 169.20–274.54 | 233.28 | 161.92 | 76.64 | 114.7% | 128.37 |
| Collatz | Emit | 120.97 | 89.54–136.68 | 68.02–146.57 | 26.29 | 8.88 | 17.41 | 24.1% | 46.31 |
| Collatz | Blood only | 289.24 | 245.16–307.79 | 204.37–332.16 | 313.85 | 222.22 | 94.01 | 113.8% | 135.86 |
| Fibonacci | Rust | 64.42 | 63.21–65.17 | 60.90–74.30 | 105.14 | 71.96 | 33.33 | 160.2% | 85.51 |
| Fibonacci | Tetanus | 168.69 | 164.08–182.94 | 162.80–187.87 | 223.44 | 157.44 | 67.68 | 133.4% | 127.70 |
| Fibonacci | Emit | 67.47 | 65.66–69.31 | 63.88–76.80 | 22.08 | 7.89 | 14.29 | 33.2% | 46.25 |
| Fibonacci | Blood only | 217.19 | 212.38–220.14 | 206.60–270.48 | 305.25 | 216.64 | 90.34 | 141.7% | 133.84 |
| Sieve | Rust | 83.37 | 81.34–85.87 | 75.24–96.20 | 118.18 | 81.53 | 37.73 | 142.1% | 94.94 |
| Sieve | Tetanus | 174.43 | 166.62–178.84 | 160.66–203.01 | 225.69 | 156.05 | 71.14 | 132.7% | 126.77 |
| Sieve | Emit | 76.32 | 72.76–83.08 | 67.52–100.28 | 23.66 | 8.12 | 15.54 | 31.5% | 44.77 |
| Sieve | Blood only | 232.68 | 229.56–236.26 | 223.91–268.43 | 327.47 | 229.75 | 96.47 | 136.9% | 133.90 |
| Strings | Rust | 101.47 | 100.11–102.29 | 95.47–103.46 | 140.23 | 104.93 | 34.71 | 139.1% | 100.30 |
| Strings | Tetanus | 164.92 | 164.29–169.10 | 161.92–182.89 | 234.79 | 169.21 | 65.00 | 140.5% | 136.28 |
| Strings | Emit | 68.03 | 67.64–72.58 | 62.83–81.81 | 21.94 | 7.86 | 14.11 | 32.4% | 44.69 |
| Strings | Blood only | 218.56 | 214.74–223.51 | 210.48–233.20 | 319.53 | 232.24 | 88.49 | 148.0% | 141.43 |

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
| Startup | Rust | 13.72 | 4.59 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.04 | 4.48 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 559.23 | 287.96 | 1.09 | 182 | 0 | 0 | 38 | 0 |
| Collatz | Tetanus | 599.31 | 291.79 | 1.08 | 175 | 1 | 0 | 22 | 0 |
| Fibonacci | Rust | 1470.54 | 361.11 | 1.09 | 183 | 0 | 0 | 42.5 | 0 |
| Fibonacci | Tetanus | 1619.54 | 277.18 | 1.08 | 175 | 1 | 0 | 28 | 0 |
| Sieve | Rust | 467.92 | 163.84 | 17.08 | 1208 | 0 | 0 | 93 | 0 |
| Sieve | Tetanus | 465.22 | 163.39 | 17.05 | 1201 | 1 | 0 | 57.5 | 0 |
| Strings | Rust | 1011.66 | 142.57 | 1.09 | 184 | 0 | 0 | 34 | 0 |
| Strings | Tetanus | 286.62 | 53.41 | 1.08 | 180 | 1 | 0 | 12.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V07.md)
