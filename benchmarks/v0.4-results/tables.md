# Tetanus benchmark tables

Started 2026-12-30T06:44:45 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.30 | 1.22–1.35 | 1.16–1.67 | 0.95 | 0.55 | 0.40 | 73.5% | 1.56 |
| Startup | Tetanus | 1.24 | 1.21–1.30 | 1.14–1.56 | 0.91 | 0.50 | 0.41 | 73.6% | 1.52 |
| Collatz | Rust | 72.19 | 70.43–72.43 | 69.69–73.87 | 71.57 | 70.87 | 0.79 | 99.2% | 1.56 |
| Collatz | Tetanus | 73.04 | 71.04–73.35 | 70.37–74.35 | 72.51 | 71.79 | 0.85 | 99.2% | 1.47 |
| Fibonacci | Rust | 88.06 | 86.91–90.80 | 85.00–94.51 | 87.43 | 86.81 | 0.97 | 99.2% | 1.56 |
| Fibonacci | Tetanus | 69.41 | 68.85–70.02 | 67.87–123.38 | 68.59 | 67.69 | 0.79 | 99.0% | 1.47 |
| Sieve | Rust | 34.31 | 33.94–34.94 | 33.26–36.59 | 33.64 | 32.28 | 1.29 | 98.0% | 17.58 |
| Sieve | Tetanus | 34.12 | 33.77–34.75 | 32.93–44.62 | 33.35 | 32.09 | 1.31 | 98.0% | 17.48 |
| Strings | Rust | 35.77 | 35.33–36.43 | 35.03–38.72 | 35.35 | 34.72 | 0.60 | 98.8% | 1.59 |
| Strings | Tetanus | 13.67 | 13.28–13.89 | 13.03–14.20 | 13.22 | 12.67 | 0.52 | 96.8% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.983× | 0.960–1.014× | 16/24 |
| Collatz | 1.010× | 1.008–1.014× | 4/24 |
| Fibonacci | 0.791× | 0.768–0.805× | 23/24 |
| Sieve | 0.994× | 0.984–1.008× | 15/24 |
| Strings | 0.377× | 0.371–0.387× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 64.86 | 62.59–69.60 | 61.57–76.92 | 102.71 | 70.50 | 32.30 | 157.6% | 86.08 |
| Startup | Tetanus | 253.39 | 249.99–262.03 | 249.65–268.05 | 316.70 | 221.52 | 96.04 | 125.5% | 134.88 |
| Startup | Emit | 101.51 | 95.81–108.19 | 94.01–111.85 | 24.27 | 9.22 | 15.13 | 24.0% | 47.60 |
| Startup | Blood only | 225.33 | 218.65–236.22 | 216.46–380.51 | 310.11 | 225.82 | 84.92 | 136.7% | 134.40 |
| Collatz | Rust | 63.68 | 63.00–64.38 | 61.25–67.93 | 100.75 | 70.63 | 30.76 | 160.0% | 89.77 |
| Collatz | Tetanus | 245.51 | 238.06–257.73 | 236.76–286.86 | 309.20 | 216.32 | 93.98 | 125.2% | 136.23 |
| Collatz | Emit | 96.91 | 94.34–99.41 | 94.02–125.21 | 22.11 | 7.89 | 14.19 | 22.9% | 46.31 |
| Collatz | Blood only | 220.68 | 214.26–232.72 | 212.06–285.56 | 293.32 | 212.77 | 81.60 | 133.5% | 136.70 |
| Fibonacci | Rust | 59.17 | 58.27–59.93 | 57.14–62.67 | 97.28 | 67.68 | 29.59 | 164.8% | 85.52 |
| Fibonacci | Tetanus | 234.24 | 233.13–245.89 | 229.96–260.67 | 305.96 | 214.31 | 91.64 | 129.5% | 136.45 |
| Fibonacci | Emit | 96.58 | 95.50–100.06 | 92.21–105.46 | 21.56 | 7.51 | 14.09 | 22.2% | 46.20 |
| Fibonacci | Blood only | 209.87 | 209.59–212.10 | 206.61–216.77 | 290.21 | 208.98 | 81.65 | 138.3% | 135.82 |
| Sieve | Rust | 69.36 | 69.10–70.22 | 68.01–71.86 | 107.24 | 76.78 | 30.86 | 156.3% | 95.33 |
| Sieve | Tetanus | 242.68 | 239.78–244.60 | 232.34–252.40 | 312.20 | 216.26 | 94.61 | 128.3% | 136.66 |
| Sieve | Emit | 96.46 | 95.29–98.34 | 92.85–111.90 | 21.45 | 7.54 | 13.92 | 22.5% | 44.78 |
| Sieve | Blood only | 217.94 | 212.05–223.03 | 206.47–253.30 | 297.44 | 215.38 | 80.53 | 134.5% | 136.38 |
| Strings | Rust | 95.90 | 94.96–97.02 | 93.88–97.98 | 136.68 | 105.62 | 31.25 | 144.4% | 100.29 |
| Strings | Tetanus | 245.69 | 244.85–248.24 | 244.38–262.21 | 324.37 | 229.85 | 94.41 | 131.0% | 142.27 |
| Strings | Emit | 97.27 | 94.23–102.02 | 89.13–107.10 | 22.15 | 7.65 | 14.50 | 23.1% | 44.69 |
| Strings | Blood only | 222.53 | 221.96–225.62 | 220.82–231.00 | 314.28 | 230.96 | 82.39 | 141.0% | 141.02 |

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
| Startup | Rust | 13.72 | 4.56 | 1.09 | 183 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.04 | 4.46 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 558.18 | 287.51 | 1.09 | 183 | 0 | 0 | 8 | 0 |
| Collatz | Tetanus | 597.97 | 290.22 | 1.08 | 175 | 1 | 0 | 8.5 | 0 |
| Fibonacci | Rust | 1469.04 | 351.94 | 1.09 | 182 | 0 | 0 | 22.5 | 0 |
| Fibonacci | Tetanus | 1618.47 | 278.03 | 1.08 | 175 | 1 | 0 | 13 | 0 |
| Sieve | Rust | 465.44 | 137.91 | 17.08 | 1208 | 0 | 0 | 5 | 0 |
| Sieve | Tetanus | 462.56 | 139.05 | 17.05 | 1201 | 1 | 0 | 5 | 0 |
| Strings | Rust | 1011.36 | 141.35 | 1.08 | 185 | 0 | 0 | 5 | 0 |
| Strings | Tetanus | 286.49 | 52.49 | 1.08 | 180 | 1 | 0 | 4 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V04.md)
