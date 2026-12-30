# Tetanus benchmark tables

Started 2026-12-30T21:46:11 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.83 | 1.62–2.07 | 1.37–2.47 | 1.30 | 0.69 | 0.61 | 72.4% | 1.56 |
| Startup | Tetanus | 1.84 | 1.61–2.00 | 1.38–2.41 | 1.36 | 0.65 | 0.68 | 72.2% | 1.52 |
| Collatz | Rust | 73.50 | 72.46–74.44 | 71.84–79.26 | 72.54 | 71.77 | 0.83 | 98.9% | 1.56 |
| Collatz | Tetanus | 74.35 | 73.72–75.69 | 73.04–77.47 | 73.49 | 72.70 | 0.82 | 99.0% | 1.47 |
| Fibonacci | Rust | 93.14 | 90.81–101.21 | 87.22–123.38 | 91.87 | 90.22 | 1.72 | 98.5% | 1.56 |
| Fibonacci | Tetanus | 70.82 | 69.72–77.07 | 68.22–113.56 | 69.67 | 68.60 | 1.34 | 98.3% | 1.47 |
| Sieve | Rust | 37.50 | 36.88–38.40 | 35.83–43.65 | 36.78 | 35.26 | 1.49 | 98.1% | 17.58 |
| Sieve | Tetanus | 37.15 | 36.74–38.44 | 35.53–41.19 | 36.40 | 34.98 | 1.51 | 98.0% | 17.48 |
| Strings | Rust | 37.58 | 37.25–38.41 | 36.38–40.35 | 36.83 | 36.14 | 0.74 | 98.3% | 1.59 |
| Strings | Tetanus | 14.32 | 13.98–14.52 | 13.62–15.17 | 13.70 | 13.01 | 0.66 | 95.8% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.036× | 0.906–1.092× | 10/24 |
| Collatz | 1.013× | 1.001–1.027× | 6/24 |
| Fibonacci | 0.764× | 0.749–0.788× | 23/24 |
| Sieve | 0.998× | 0.965–1.028× | 13/24 |
| Strings | 0.376× | 0.372–0.389× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 66.91 | 65.68–72.39 | 64.44–83.75 | 105.53 | 71.16 | 34.73 | 155.8% | 85.97 |
| Startup | Tetanus | 178.14 | 168.13–193.22 | 162.79–245.99 | 239.92 | 170.02 | 69.89 | 134.5% | 131.28 |
| Startup | Emit | 75.77 | 67.49–81.33 | 64.00–103.45 | 25.41 | 9.36 | 16.05 | 35.6% | 47.52 |
| Startup | Blood only | 225.87 | 224.67–260.32 | 212.04–323.12 | 328.93 | 236.64 | 94.19 | 145.2% | 133.81 |
| Collatz | Rust | 68.54 | 66.90–72.23 | 64.77–83.94 | 109.33 | 76.36 | 34.49 | 160.3% | 89.73 |
| Collatz | Tetanus | 184.75 | 176.20–196.70 | 161.66–225.70 | 220.63 | 157.44 | 63.13 | 121.6% | 128.16 |
| Collatz | Emit | 95.89 | 81.27–129.12 | 72.42–218.28 | 23.49 | 8.45 | 15.04 | 25.2% | 46.30 |
| Collatz | Blood only | 233.62 | 221.87–244.16 | 214.19–278.89 | 311.77 | 221.12 | 90.16 | 133.7% | 136.23 |
| Fibonacci | Rust | 63.05 | 60.33–63.38 | 58.80–64.88 | 102.32 | 71.15 | 31.51 | 163.7% | 85.52 |
| Fibonacci | Tetanus | 164.73 | 158.70–169.03 | 153.15–171.29 | 221.12 | 158.67 | 63.65 | 135.2% | 127.80 |
| Fibonacci | Emit | 69.38 | 67.74–71.32 | 66.08–90.81 | 22.23 | 7.87 | 14.39 | 32.2% | 46.23 |
| Fibonacci | Blood only | 214.02 | 210.49–233.66 | 195.89–339.84 | 311.02 | 219.60 | 88.26 | 143.6% | 130.96 |
| Sieve | Rust | 73.84 | 71.77–75.83 | 69.42–78.67 | 112.42 | 78.99 | 33.67 | 153.4% | 95.43 |
| Sieve | Tetanus | 158.66 | 153.88–160.75 | 150.62–164.03 | 214.89 | 153.15 | 61.04 | 137.9% | 126.59 |
| Sieve | Emit | 69.74 | 68.54–73.15 | 66.84–84.29 | 21.59 | 7.67 | 13.92 | 30.2% | 44.79 |
| Sieve | Blood only | 217.97 | 215.81–226.55 | 199.93–236.50 | 312.07 | 225.16 | 87.28 | 143.6% | 136.80 |
| Strings | Rust | 99.38 | 97.70–100.77 | 97.32–107.20 | 138.77 | 105.48 | 33.28 | 140.0% | 100.33 |
| Strings | Tetanus | 172.84 | 165.56–181.14 | 157.58–189.03 | 232.81 | 168.46 | 64.69 | 135.9% | 136.10 |
| Strings | Emit | 68.23 | 67.12–68.99 | 66.38–69.58 | 20.95 | 7.66 | 13.30 | 30.9% | 44.66 |
| Strings | Blood only | 223.72 | 211.04–235.68 | 210.88–243.34 | 325.60 | 239.47 | 87.24 | 145.1% | 142.09 |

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
| Startup | Rust | 13.81 | 6.49 | 1.09 | 182 | 0 | 0 | 15.5 | 0 |
| Startup | Tetanus | 13.23 | 5.84 | 1.09 | 180 | 1 | 0 | 14 | 0 |
| Collatz | Rust | 559.10 | 286.81 | 1.09 | 182 | 0 | 0 | 51.5 | 0 |
| Collatz | Tetanus | 599.19 | 291.02 | 1.08 | 175 | 1 | 0 | 43 | 0 |
| Fibonacci | Rust | 1469.30 | 348.40 | 1.09 | 183 | 0 | 0 | 229 | 0 |
| Fibonacci | Tetanus | 1618.89 | 271.13 | 1.08 | 175 | 1 | 0 | 157 | 0 |
| Sieve | Rust | 465.86 | 146.87 | 17.08 | 1208 | 0 | 0 | 11.5 | 0 |
| Sieve | Tetanus | 462.85 | 148.31 | 17.05 | 1201 | 1 | 0 | 14 | 0 |
| Strings | Rust | 1011.41 | 143.45 | 1.09 | 184 | 0 | 0 | 12.5 | 0 |
| Strings | Tetanus | 286.49 | 53.29 | 1.08 | 180 | 1 | 0 | 7.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V14.md)
