# Tetanus benchmark tables

Started 2026-12-31T00:12:46 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.57 | 1.54–1.62 | 1.44–1.70 | 1.14 | 0.61 | 0.53 | 73.1% | 1.58 |
| Startup | Tetanus | 1.54 | 1.51–1.60 | 1.47–2.41 | 1.12 | 0.58 | 0.55 | 73.1% | 1.53 |
| Collatz | Rust | 73.47 | 73.34–73.95 | 73.20–75.38 | 72.77 | 71.98 | 0.79 | 99.1% | 1.58 |
| Collatz | Tetanus | 74.44 | 74.33–74.70 | 74.03–79.82 | 73.74 | 72.88 | 0.86 | 99.1% | 1.48 |
| Fibonacci | Rust | 88.56 | 87.41–91.02 | 86.27–112.59 | 87.56 | 86.58 | 0.84 | 99.2% | 1.58 |
| Fibonacci | Tetanus | 69.87 | 69.17–70.90 | 68.66–76.90 | 69.19 | 68.22 | 0.82 | 99.0% | 1.48 |
| Sieve | Rust | 38.12 | 37.01–41.41 | 35.48–55.13 | 37.38 | 35.84 | 1.43 | 98.1% | 17.59 |
| Sieve | Tetanus | 37.60 | 36.70–38.34 | 35.45–50.02 | 36.81 | 35.23 | 1.49 | 97.9% | 17.52 |
| Strings | Rust | 37.41 | 37.21–38.12 | 36.15–40.66 | 36.67 | 35.74 | 0.89 | 98.1% | 1.61 |
| Strings | Tetanus | 14.29 | 14.17–14.46 | 13.95–14.85 | 13.71 | 12.98 | 0.70 | 95.8% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.993× | 0.971–1.027× | 13/24 |
| Collatz | 1.013× | 1.008–1.017× | 2/24 |
| Fibonacci | 0.789× | 0.764–0.798× | 24/24 |
| Sieve | 0.980× | 0.955–1.000× | 18/24 |
| Strings | 0.381× | 0.372–0.388× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 69.70 | 68.92–71.76 | 67.03–74.62 | 106.64 | 72.24 | 35.20 | 150.1% | 86.99 |
| Startup | Tetanus | 181.18 | 178.93–188.37 | 171.22–196.65 | 231.26 | 164.50 | 66.44 | 123.6% | 131.08 |
| Startup | Emit | 81.99 | 77.41–84.55 | 72.81–103.83 | 26.60 | 9.91 | 16.68 | 32.3% | 47.73 |
| Startup | Blood only | 235.14 | 226.09–244.42 | 214.35–268.41 | 323.96 | 233.50 | 89.65 | 135.9% | 134.82 |
| Collatz | Rust | 72.14 | 71.38–75.11 | 69.99–87.41 | 109.80 | 75.05 | 34.87 | 151.1% | 90.82 |
| Collatz | Tetanus | 174.91 | 169.91–180.21 | 168.64–190.03 | 218.43 | 155.90 | 65.44 | 126.9% | 128.10 |
| Collatz | Emit | 70.97 | 65.70–83.62 | 53.05–93.03 | 24.91 | 8.71 | 16.23 | 34.6% | 46.45 |
| Collatz | Blood only | 229.89 | 214.14–241.81 | 208.72–264.63 | 323.54 | 230.55 | 90.83 | 141.2% | 131.88 |
| Fibonacci | Rust | 68.72 | 65.14–69.50 | 63.64–71.08 | 101.30 | 67.51 | 33.89 | 149.5% | 86.66 |
| Fibonacci | Tetanus | 171.89 | 167.43–173.66 | 162.49–192.67 | 222.27 | 157.01 | 66.62 | 129.9% | 127.67 |
| Fibonacci | Emit | 73.51 | 69.12–77.61 | 50.76–99.00 | 23.89 | 8.19 | 15.66 | 32.7% | 46.41 |
| Fibonacci | Blood only | 222.54 | 214.22–249.28 | 212.66–340.32 | 313.05 | 221.26 | 89.57 | 136.1% | 131.06 |
| Sieve | Rust | 76.62 | 74.97–78.72 | 74.86–81.50 | 114.79 | 80.94 | 33.88 | 149.2% | 96.52 |
| Sieve | Tetanus | 166.18 | 160.16–172.44 | 156.62–183.86 | 221.58 | 157.31 | 64.79 | 134.5% | 126.85 |
| Sieve | Emit | 78.00 | 67.13–82.64 | 65.52–87.27 | 23.54 | 8.04 | 15.51 | 30.2% | 44.87 |
| Sieve | Blood only | 224.95 | 221.43–229.39 | 215.48–237.80 | 317.43 | 223.55 | 90.80 | 143.0% | 135.08 |
| Strings | Rust | 106.24 | 105.18–107.99 | 103.47–109.14 | 143.68 | 107.86 | 35.36 | 134.2% | 101.34 |
| Strings | Tetanus | 174.29 | 172.74–175.95 | 167.68–182.74 | 244.40 | 176.17 | 68.04 | 139.9% | 136.34 |
| Strings | Emit | 72.33 | 68.90–78.88 | 68.06–138.35 | 23.67 | 8.24 | 15.43 | 32.5% | 44.73 |
| Strings | Blood only | 238.09 | 227.90–244.25 | 217.64–290.04 | 335.85 | 245.79 | 91.48 | 139.8% | 142.49 |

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
| Startup | Rust | 13.78 | 5.74 | 1.09 | 184 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.10 | 5.56 | 1.09 | 181 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.25 | 287.17 | 1.09 | 183 | 0 | 0 | 20.5 | 0 |
| Collatz | Tetanus | 598.33 | 290.58 | 1.08 | 176 | 1 | 0 | 21.5 | 0 |
| Fibonacci | Rust | 1469.81 | 347.87 | 1.09 | 184 | 0 | 0 | 37.5 | 0 |
| Fibonacci | Tetanus | 1619.72 | 274.63 | 1.08 | 176 | 1 | 0 | 22.5 | 0 |
| Sieve | Rust | 464.94 | 209.29 | 17.08 | 1209 | 0 | 0 | 5 | 0 |
| Sieve | Tetanus | 462.37 | 198.28 | 17.06 | 1203 | 1 | 0 | 5 | 0 |
| Strings | Rust | 1011.39 | 146.58 | 1.09 | 185 | 0 | 0 | 14.5 | 0 |
| Strings | Tetanus | 286.61 | 54.45 | 1.08 | 181 | 1 | 0 | 9 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V20.md)
