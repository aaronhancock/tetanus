# Tetanus benchmark tables

Started 2026-12-30T20:11:00 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.30 | 1.26–1.36 | 1.16–1.65 | 0.95 | 0.55 | 0.41 | 72.9% | 1.56 |
| Startup | Tetanus | 1.27 | 1.21–1.38 | 1.16–1.52 | 0.93 | 0.50 | 0.42 | 72.1% | 1.52 |
| Collatz | Rust | 73.06 | 72.76–73.45 | 72.37–81.20 | 72.45 | 71.63 | 0.88 | 99.1% | 1.56 |
| Collatz | Tetanus | 73.89 | 73.56–74.53 | 73.18–75.44 | 73.28 | 72.47 | 0.86 | 99.1% | 1.47 |
| Fibonacci | Rust | 92.44 | 88.93–100.26 | 85.23–135.41 | 91.38 | 90.25 | 1.37 | 98.6% | 1.56 |
| Fibonacci | Tetanus | 71.95 | 70.08–75.82 | 68.75–120.38 | 70.87 | 69.67 | 1.24 | 98.2% | 1.47 |
| Sieve | Rust | 37.53 | 36.96–38.43 | 35.24–40.52 | 36.83 | 35.42 | 1.38 | 98.0% | 17.58 |
| Sieve | Tetanus | 37.78 | 36.82–38.47 | 35.05–40.66 | 37.03 | 35.50 | 1.45 | 98.0% | 17.48 |
| Strings | Rust | 37.24 | 36.67–38.65 | 36.28–44.17 | 36.55 | 35.83 | 0.69 | 98.4% | 1.58 |
| Strings | Tetanus | 14.27 | 14.08–14.52 | 13.74–17.04 | 13.75 | 13.07 | 0.66 | 96.0% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.977× | 0.940–1.008× | 17/24 |
| Collatz | 1.012× | 1.009–1.014× | 2/24 |
| Fibonacci | 0.772× | 0.751–0.804× | 23/24 |
| Sieve | 0.997× | 0.983–1.026× | 13/24 |
| Strings | 0.380× | 0.371–0.390× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 63.60 | 62.04–65.67 | 60.19–86.40 | 103.62 | 71.27 | 31.55 | 160.8% | 85.98 |
| Startup | Tetanus | 162.53 | 161.11–165.36 | 159.15–193.98 | 224.03 | 162.34 | 61.77 | 136.2% | 131.12 |
| Startup | Emit | 71.95 | 69.55–73.84 | 64.58–79.21 | 23.91 | 9.27 | 14.64 | 33.7% | 47.65 |
| Startup | Blood only | 206.82 | 201.13–210.10 | 194.82–214.52 | 300.91 | 219.92 | 81.43 | 145.8% | 134.85 |
| Collatz | Rust | 65.78 | 65.42–66.72 | 63.86–74.07 | 105.40 | 72.64 | 31.50 | 158.0% | 89.77 |
| Collatz | Tetanus | 168.48 | 166.48–170.30 | 164.30–179.00 | 219.91 | 156.46 | 63.47 | 129.8% | 128.41 |
| Collatz | Emit | 69.72 | 67.78–72.40 | 64.96–100.98 | 22.11 | 8.05 | 13.96 | 31.6% | 46.31 |
| Collatz | Blood only | 208.97 | 207.44–213.92 | 204.41–226.31 | 307.36 | 222.49 | 83.77 | 143.1% | 134.77 |
| Fibonacci | Rust | 62.15 | 61.04–64.28 | 58.80–68.13 | 100.40 | 68.92 | 31.31 | 164.5% | 85.51 |
| Fibonacci | Tetanus | 171.39 | 167.79–176.69 | 164.81–212.65 | 223.81 | 160.46 | 63.57 | 129.8% | 127.62 |
| Fibonacci | Emit | 70.78 | 68.65–72.64 | 63.80–134.14 | 21.74 | 7.81 | 13.92 | 30.5% | 46.14 |
| Fibonacci | Blood only | 207.84 | 205.86–214.23 | 202.63–286.47 | 305.48 | 221.62 | 83.41 | 144.3% | 133.91 |
| Sieve | Rust | 72.99 | 71.69–74.25 | 70.21–75.83 | 108.94 | 76.46 | 32.32 | 150.1% | 95.41 |
| Sieve | Tetanus | 151.82 | 150.67–152.70 | 145.85–157.79 | 211.57 | 154.34 | 58.18 | 138.6% | 126.45 |
| Sieve | Emit | 71.51 | 68.16–82.69 | 67.06–106.70 | 21.10 | 7.56 | 13.54 | 29.0% | 44.78 |
| Sieve | Blood only | 214.91 | 205.71–221.83 | 202.04–225.01 | 300.02 | 216.86 | 83.16 | 139.3% | 136.71 |
| Strings | Rust | 99.54 | 97.74–101.37 | 97.42–122.21 | 140.22 | 107.62 | 33.27 | 140.2% | 100.33 |
| Strings | Tetanus | 165.87 | 163.13–168.84 | 158.77–176.53 | 230.06 | 167.76 | 61.86 | 139.2% | 136.22 |
| Strings | Emit | 70.57 | 69.25–77.85 | 64.80–80.56 | 21.46 | 7.78 | 13.69 | 30.9% | 44.69 |
| Strings | Blood only | 226.08 | 216.21–228.49 | 212.80–251.99 | 321.06 | 234.57 | 86.64 | 144.4% | 141.85 |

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
| Startup | Rust | 13.74 | 4.61 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.03 | 4.65 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.10 | 286.03 | 1.09 | 182 | 0 | 0 | 21.5 | 0 |
| Collatz | Tetanus | 598.03 | 289.89 | 1.08 | 175 | 1 | 0 | 19.5 | 0 |
| Fibonacci | Rust | 1469.48 | 351.08 | 1.09 | 182 | 0 | 0 | 172.5 | 0 |
| Fibonacci | Tetanus | 1620.11 | 274.36 | 1.08 | 175 | 1 | 0 | 103.5 | 0 |
| Sieve | Rust | 465.37 | 154.94 | 17.08 | 1208 | 0 | 0 | 14 | 0 |
| Sieve | Tetanus | 462.02 | 149.05 | 17.05 | 1201 | 1 | 0 | 21.5 | 0 |
| Strings | Rust | 1011.72 | 144.86 | 1.09 | 184 | 0 | 0 | 12.5 | 0 |
| Strings | Tetanus | 286.62 | 54.21 | 1.08 | 180 | 1 | 0 | 7 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V11.md)
