# Tetanus benchmark tables

Started 2026-12-30T22:46:35 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.39 | 1.34–1.41 | 1.26–1.63 | 1.00 | 0.56 | 0.45 | 73.3% | 1.56 |
| Startup | Tetanus | 1.49 | 1.42–1.52 | 1.33–1.72 | 1.07 | 0.55 | 0.52 | 71.8% | 1.52 |
| Collatz | Rust | 70.60 | 70.09–72.60 | 69.16–72.94 | 70.07 | 69.09 | 0.93 | 99.2% | 1.56 |
| Collatz | Tetanus | 71.81 | 70.55–73.43 | 69.97–74.18 | 71.26 | 70.29 | 0.93 | 99.2% | 1.47 |
| Fibonacci | Rust | 87.54 | 85.76–91.42 | 84.19–100.10 | 86.98 | 85.86 | 1.03 | 99.3% | 1.56 |
| Fibonacci | Tetanus | 68.54 | 68.08–69.72 | 67.36–73.23 | 67.90 | 66.95 | 0.98 | 99.2% | 1.47 |
| Sieve | Rust | 37.88 | 34.75–39.55 | 33.95–50.94 | 36.95 | 34.81 | 1.88 | 97.7% | 17.58 |
| Sieve | Tetanus | 37.69 | 34.45–38.95 | 33.62–43.27 | 36.78 | 34.55 | 2.19 | 97.6% | 17.48 |
| Strings | Rust | 36.37 | 35.87–36.94 | 35.06–38.26 | 35.85 | 35.18 | 0.61 | 98.7% | 1.59 |
| Strings | Tetanus | 13.88 | 13.52–14.10 | 13.19–16.60 | 13.29 | 12.74 | 0.58 | 96.3% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.073× | 1.005–1.117× | 4/24 |
| Collatz | 1.011× | 1.004–1.017× | 4/24 |
| Fibonacci | 0.783× | 0.757–0.799× | 24/24 |
| Sieve | 0.993× | 0.980–1.008× | 16/24 |
| Strings | 0.380× | 0.374–0.387× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 67.19 | 65.06–68.01 | 61.85–69.18 | 105.42 | 70.53 | 33.62 | 158.1% | 85.95 |
| Startup | Tetanus | 167.56 | 162.88–173.57 | 159.52–205.47 | 223.33 | 161.05 | 62.90 | 132.9% | 131.30 |
| Startup | Emit | 72.61 | 70.00–74.85 | 65.40–96.20 | 25.01 | 9.58 | 15.57 | 34.0% | 47.55 |
| Startup | Blood only | 206.53 | 202.93–219.05 | 201.72–251.66 | 302.70 | 219.31 | 83.80 | 146.6% | 134.20 |
| Collatz | Rust | 67.10 | 65.29–67.88 | 63.04–74.20 | 105.15 | 72.83 | 32.94 | 157.9% | 89.77 |
| Collatz | Tetanus | 164.84 | 156.87–172.32 | 151.01–180.18 | 221.97 | 158.63 | 63.26 | 137.6% | 128.21 |
| Collatz | Emit | 68.58 | 68.27–70.56 | 68.09–73.49 | 21.87 | 7.94 | 13.95 | 31.6% | 46.29 |
| Collatz | Blood only | 209.98 | 204.28–218.40 | 198.27–239.76 | 296.53 | 211.60 | 86.69 | 142.1% | 136.90 |
| Fibonacci | Rust | 61.01 | 59.57–63.05 | 58.31–65.91 | 106.46 | 73.40 | 31.37 | 167.6% | 85.51 |
| Fibonacci | Tetanus | 155.72 | 153.10–160.15 | 152.14–172.91 | 214.14 | 155.05 | 59.38 | 136.2% | 127.75 |
| Fibonacci | Emit | 70.06 | 67.47–72.75 | 65.02–81.13 | 20.91 | 7.46 | 13.46 | 30.8% | 46.14 |
| Fibonacci | Blood only | 200.74 | 198.53–205.01 | 193.83–223.72 | 292.70 | 213.10 | 81.16 | 144.4% | 130.80 |
| Sieve | Rust | 73.67 | 71.52–75.08 | 68.45–95.89 | 114.83 | 82.39 | 33.33 | 155.0% | 95.30 |
| Sieve | Tetanus | 154.91 | 148.80–163.95 | 146.92–176.55 | 207.50 | 149.70 | 59.22 | 134.6% | 126.51 |
| Sieve | Emit | 68.86 | 67.96–75.20 | 66.16–115.69 | 21.37 | 7.58 | 13.78 | 29.9% | 44.78 |
| Sieve | Blood only | 208.22 | 204.56–211.43 | 197.74–242.02 | 293.49 | 211.69 | 84.95 | 143.3% | 135.91 |
| Strings | Rust | 101.88 | 100.16–104.68 | 99.30–115.33 | 140.35 | 106.57 | 33.78 | 138.2% | 100.28 |
| Strings | Tetanus | 172.06 | 166.20–179.23 | 156.99–200.66 | 236.84 | 169.96 | 66.88 | 137.1% | 136.16 |
| Strings | Emit | 74.36 | 71.12–79.21 | 64.04–99.19 | 23.03 | 8.01 | 15.05 | 31.3% | 44.67 |
| Strings | Blood only | 235.20 | 228.02–254.18 | 215.90–312.14 | 336.77 | 244.81 | 92.18 | 140.5% | 142.25 |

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
| Startup | Rust | 13.73 | 4.98 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.06 | 4.99 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.08 | 286.96 | 1.09 | 182 | 0 | 0 | 10 | 0 |
| Collatz | Tetanus | 598.22 | 290.22 | 1.08 | 175 | 1 | 0 | 9.5 | 0 |
| Fibonacci | Rust | 1471.89 | 353.80 | 1.09 | 183 | 0 | 0 | 11.5 | 0 |
| Fibonacci | Tetanus | 1620.78 | 275.60 | 1.08 | 175 | 1 | 0 | 10 | 0 |
| Sieve | Rust | 467.00 | 142.16 | 17.08 | 1208 | 0 | 0 | 21.5 | 0 |
| Sieve | Tetanus | 465.32 | 145.98 | 17.05 | 1201 | 1 | 0 | 18.5 | 0 |
| Strings | Rust | 1011.44 | 143.18 | 1.09 | 185 | 0 | 0 | 8 | 0 |
| Strings | Tetanus | 286.48 | 53.30 | 1.08 | 180 | 1 | 0 | 4.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V17.md)
