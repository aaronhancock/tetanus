# Tetanus benchmark tables

Started 2026-12-30T19:41:41 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.28 | 1.26–1.32 | 1.22–1.46 | 0.94 | 0.53 | 0.40 | 73.4% | 1.56 |
| Startup | Tetanus | 1.27 | 1.24–1.29 | 1.23–1.42 | 0.92 | 0.50 | 0.43 | 72.3% | 1.52 |
| Collatz | Rust | 72.91 | 72.79–73.49 | 72.38–76.62 | 72.22 | 71.29 | 0.91 | 99.0% | 1.56 |
| Collatz | Tetanus | 73.85 | 73.57–74.32 | 73.39–78.78 | 73.12 | 72.11 | 0.93 | 99.1% | 1.47 |
| Fibonacci | Rust | 92.27 | 90.00–93.96 | 87.23–164.91 | 90.37 | 88.60 | 1.51 | 98.5% | 1.56 |
| Fibonacci | Tetanus | 70.35 | 69.18–72.08 | 68.45–141.28 | 69.29 | 68.11 | 1.10 | 98.6% | 1.47 |
| Sieve | Rust | 37.15 | 36.69–37.80 | 35.11–41.80 | 36.42 | 34.86 | 1.52 | 98.0% | 17.58 |
| Sieve | Tetanus | 36.81 | 35.82–37.32 | 35.05–39.26 | 36.06 | 34.40 | 1.55 | 97.9% | 17.48 |
| Strings | Rust | 37.20 | 36.82–37.88 | 36.37–41.49 | 36.48 | 35.59 | 0.81 | 98.1% | 1.59 |
| Strings | Tetanus | 14.31 | 14.10–14.52 | 13.82–15.44 | 13.68 | 12.93 | 0.70 | 95.7% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.988× | 0.978–1.019× | 13/24 |
| Collatz | 1.011× | 1.006–1.017× | 2/24 |
| Fibonacci | 0.774× | 0.745–0.794× | 23/24 |
| Sieve | 0.999× | 0.978–1.008× | 14/24 |
| Strings | 0.383× | 0.378–0.391× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 66.02 | 64.89–70.31 | 63.04–77.49 | 104.00 | 71.92 | 32.17 | 157.4% | 85.96 |
| Startup | Tetanus | 174.99 | 167.70–191.28 | 165.79–215.94 | 231.15 | 166.39 | 64.10 | 129.2% | 130.97 |
| Startup | Emit | 74.29 | 70.79–75.91 | 64.91–97.05 | 23.85 | 9.14 | 14.80 | 32.8% | 47.57 |
| Startup | Blood only | 217.28 | 211.62–225.87 | 208.34–242.86 | 312.39 | 225.65 | 85.97 | 144.2% | 135.30 |
| Collatz | Rust | 66.12 | 65.99–66.32 | 65.07–70.37 | 103.89 | 72.65 | 31.71 | 156.7% | 89.74 |
| Collatz | Tetanus | 167.06 | 164.82–172.12 | 162.29–187.99 | 226.67 | 161.30 | 64.34 | 131.8% | 128.13 |
| Collatz | Emit | 70.74 | 69.69–82.82 | 66.89–178.19 | 22.34 | 8.13 | 14.13 | 30.9% | 46.46 |
| Collatz | Blood only | 211.96 | 203.03–218.65 | 198.34–223.62 | 301.32 | 215.59 | 85.22 | 144.3% | 135.68 |
| Fibonacci | Rust | 64.01 | 63.29–66.29 | 62.10–72.72 | 102.76 | 68.92 | 32.26 | 159.5% | 85.52 |
| Fibonacci | Tetanus | 171.18 | 166.61–175.72 | 161.38–295.88 | 225.85 | 162.16 | 63.61 | 133.2% | 127.69 |
| Fibonacci | Emit | 69.39 | 68.59–76.58 | 66.90–89.03 | 22.42 | 7.84 | 14.57 | 31.2% | 46.14 |
| Fibonacci | Blood only | 215.95 | 207.50–221.29 | 205.87–233.94 | 305.13 | 221.24 | 85.27 | 142.7% | 136.03 |
| Sieve | Rust | 72.38 | 70.19–74.99 | 69.19–83.53 | 112.37 | 78.73 | 32.80 | 153.8% | 95.30 |
| Sieve | Tetanus | 169.51 | 155.07–175.06 | 150.82–209.16 | 222.09 | 157.34 | 64.33 | 133.1% | 126.55 |
| Sieve | Emit | 71.64 | 69.83–79.94 | 66.88–82.63 | 21.48 | 7.55 | 13.91 | 30.0% | 44.78 |
| Sieve | Blood only | 207.20 | 203.22–211.53 | 201.91–262.83 | 304.45 | 217.99 | 85.33 | 145.7% | 136.43 |
| Strings | Rust | 101.21 | 100.31–106.93 | 99.52–114.20 | 143.80 | 107.66 | 36.33 | 138.9% | 100.35 |
| Strings | Tetanus | 166.87 | 165.40–167.49 | 163.34–171.48 | 230.27 | 166.50 | 63.82 | 139.4% | 135.97 |
| Strings | Emit | 83.31 | 80.06–89.72 | 77.89–97.44 | 22.09 | 7.73 | 14.32 | 26.8% | 44.67 |
| Strings | Blood only | 222.72 | 219.63–223.98 | 216.29–232.09 | 329.35 | 241.42 | 88.45 | 148.0% | 142.02 |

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
| Startup | Rust | 13.71 | 4.73 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.04 | 4.73 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.39 | 286.89 | 1.09 | 182 | 0 | 0 | 23.5 | 0 |
| Collatz | Tetanus | 598.21 | 289.79 | 1.08 | 175 | 1 | 0 | 23.5 | 0 |
| Fibonacci | Rust | 1469.22 | 349.34 | 1.09 | 183 | 0 | 0 | 166 | 0 |
| Fibonacci | Tetanus | 1618.48 | 269.97 | 1.08 | 175 | 1 | 0 | 97.5 | 0 |
| Sieve | Rust | 465.85 | 146.27 | 17.08 | 1208 | 0 | 0 | 14 | 0 |
| Sieve | Tetanus | 462.83 | 141.17 | 17.05 | 1201 | 1 | 0 | 16.5 | 0 |
| Strings | Rust | 1011.69 | 143.58 | 1.09 | 184 | 0 | 0 | 34.5 | 0 |
| Strings | Tetanus | 286.64 | 53.65 | 1.08 | 180 | 1 | 0 | 8.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V10.md)
