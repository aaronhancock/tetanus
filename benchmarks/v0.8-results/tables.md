# Tetanus benchmark tables

Started 2026-12-30T18:45:44 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.41 | 1.32–1.54 | 1.20–2.00 | 1.01 | 0.57 | 0.44 | 72.5% | 1.56 |
| Startup | Tetanus | 1.40 | 1.26–1.50 | 1.15–2.15 | 1.02 | 0.54 | 0.47 | 72.6% | 1.52 |
| Collatz | Rust | 73.18 | 72.73–73.91 | 71.97–80.94 | 72.46 | 71.30 | 1.23 | 99.0% | 1.56 |
| Collatz | Tetanus | 74.19 | 73.61–74.67 | 72.97–79.48 | 73.34 | 72.09 | 1.21 | 98.9% | 1.47 |
| Fibonacci | Rust | 87.69 | 86.75–88.28 | 84.74–99.59 | 86.98 | 85.91 | 1.01 | 99.3% | 1.56 |
| Fibonacci | Tetanus | 69.12 | 68.22–71.01 | 67.12–74.39 | 68.53 | 67.68 | 0.87 | 99.2% | 1.47 |
| Sieve | Rust | 37.41 | 36.37–39.06 | 35.25–55.74 | 36.57 | 34.92 | 1.61 | 97.7% | 17.58 |
| Sieve | Tetanus | 37.11 | 36.35–40.17 | 35.00–59.90 | 36.34 | 34.89 | 1.69 | 97.7% | 17.48 |
| Strings | Rust | 36.05 | 35.40–36.39 | 34.92–38.90 | 35.52 | 34.77 | 0.62 | 98.7% | 1.59 |
| Strings | Tetanus | 13.67 | 13.44–13.88 | 12.99–14.34 | 13.22 | 12.62 | 0.60 | 96.7% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.984× | 0.948–1.009× | 17/24 |
| Collatz | 1.011× | 1.002–1.019× | 5/24 |
| Fibonacci | 0.794× | 0.772–0.812× | 24/24 |
| Sieve | 1.000× | 0.975–1.019× | 12/24 |
| Strings | 0.380× | 0.371–0.387× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 69.43 | 67.56–71.21 | 64.76–79.52 | 109.16 | 73.56 | 36.17 | 157.1% | 85.95 |
| Startup | Tetanus | 194.53 | 182.12–199.23 | 172.32–204.68 | 246.62 | 172.05 | 77.10 | 128.8% | 131.16 |
| Startup | Emit | 72.94 | 68.23–79.05 | 59.42–79.80 | 25.76 | 9.58 | 16.17 | 37.4% | 47.51 |
| Startup | Blood only | 228.89 | 214.46–244.12 | 207.14–248.34 | 324.04 | 232.12 | 93.98 | 142.4% | 135.51 |
| Collatz | Rust | 66.28 | 64.07–70.14 | 62.91–73.44 | 107.41 | 73.50 | 33.23 | 160.0% | 89.77 |
| Collatz | Tetanus | 171.67 | 167.03–175.77 | 162.19–190.67 | 221.06 | 158.90 | 65.28 | 131.4% | 128.46 |
| Collatz | Emit | 77.41 | 71.84–87.69 | 67.65–157.11 | 23.67 | 8.45 | 15.27 | 28.8% | 46.50 |
| Collatz | Blood only | 217.93 | 211.96–223.20 | 203.43–241.38 | 299.00 | 214.81 | 84.59 | 137.6% | 136.69 |
| Fibonacci | Rust | 68.71 | 66.95–76.82 | 64.40–92.27 | 109.62 | 72.46 | 36.59 | 151.5% | 85.34 |
| Fibonacci | Tetanus | 179.82 | 175.98–190.56 | 166.65–213.20 | 230.23 | 158.62 | 71.32 | 127.1% | 127.57 |
| Fibonacci | Emit | 87.46 | 76.44–96.04 | 64.96–114.15 | 26.85 | 8.60 | 18.25 | 32.7% | 46.20 |
| Fibonacci | Blood only | 229.65 | 221.20–262.76 | 205.00–507.93 | 322.17 | 226.80 | 92.09 | 137.2% | 133.20 |
| Sieve | Rust | 76.72 | 74.21–102.69 | 71.58–234.77 | 116.84 | 81.96 | 37.79 | 146.4% | 95.22 |
| Sieve | Tetanus | 175.33 | 169.79–197.72 | 164.94–251.35 | 230.35 | 162.35 | 70.36 | 131.0% | 126.83 |
| Sieve | Emit | 82.44 | 77.97–85.58 | 70.09–105.35 | 25.09 | 8.39 | 16.48 | 31.1% | 44.80 |
| Sieve | Blood only | 258.96 | 229.26–276.22 | 209.47–374.23 | 320.31 | 227.53 | 95.26 | 128.0% | 134.57 |
| Strings | Rust | 99.58 | 96.77–101.89 | 92.91–113.33 | 138.77 | 106.54 | 32.38 | 141.1% | 100.27 |
| Strings | Tetanus | 171.33 | 159.91–180.14 | 152.70–209.67 | 234.04 | 169.05 | 67.69 | 138.3% | 136.20 |
| Strings | Emit | 70.26 | 69.05–74.45 | 65.99–78.13 | 22.80 | 7.97 | 14.76 | 31.8% | 44.69 |
| Strings | Blood only | 213.35 | 209.33–220.62 | 205.17–228.31 | 316.88 | 232.75 | 84.79 | 148.7% | 141.07 |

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
| Startup | Rust | 15.03 | 8.23 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.14 | 6.19 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.14 | 286.88 | 1.09 | 182 | 0 | 0 | 44.5 | 0 |
| Collatz | Tetanus | 598.38 | 290.25 | 1.08 | 175 | 1 | 0 | 54.5 | 0 |
| Fibonacci | Rust | 1470.31 | 351.57 | 1.09 | 183 | 0 | 0 | 12.5 | 0 |
| Fibonacci | Tetanus | 1619.92 | 277.24 | 1.08 | 175 | 1 | 0 | 11.5 | 0 |
| Sieve | Rust | 466.64 | 145.12 | 17.08 | 1208 | 0 | 0 | 33.5 | 0 |
| Sieve | Tetanus | 465.51 | 149.82 | 17.05 | 1201 | 1 | 0 | 30.5 | 0 |
| Strings | Rust | 1011.58 | 143.08 | 1.09 | 184 | 0 | 0 | 6 | 0 |
| Strings | Tetanus | 286.63 | 54.07 | 1.08 | 180 | 1 | 0 | 4 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V08.md)
