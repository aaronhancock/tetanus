# Tetanus benchmark tables

Started 2026-12-30T22:09:02 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.44 | 1.35–1.56 | 1.25–3.18 | 0.99 | 0.58 | 0.43 | 72.2% | 1.56 |
| Startup | Tetanus | 1.34 | 1.27–1.43 | 1.20–2.21 | 0.96 | 0.52 | 0.44 | 72.7% | 1.52 |
| Collatz | Rust | 73.94 | 73.18–76.80 | 71.96–120.14 | 73.09 | 72.02 | 1.04 | 98.9% | 1.56 |
| Collatz | Tetanus | 74.77 | 74.18–75.47 | 72.56–99.02 | 73.90 | 72.76 | 1.10 | 98.9% | 1.47 |
| Fibonacci | Rust | 92.11 | 90.00–93.57 | 87.14–148.66 | 90.96 | 89.26 | 1.29 | 98.8% | 1.56 |
| Fibonacci | Tetanus | 70.74 | 69.53–72.21 | 68.66–160.67 | 69.71 | 68.44 | 1.04 | 98.6% | 1.47 |
| Sieve | Rust | 38.65 | 37.05–39.41 | 34.40–43.65 | 37.73 | 36.05 | 1.69 | 97.5% | 17.58 |
| Sieve | Tetanus | 37.44 | 36.55–38.98 | 34.48–57.56 | 36.44 | 34.64 | 1.71 | 97.6% | 17.48 |
| Strings | Rust | 36.69 | 36.26–37.10 | 35.63–38.85 | 36.15 | 35.43 | 0.70 | 98.6% | 1.58 |
| Strings | Tetanus | 14.06 | 13.78–14.30 | 13.50–14.63 | 13.52 | 12.92 | 0.57 | 96.5% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.929× | 0.861–1.007× | 17/24 |
| Collatz | 1.008× | 0.989–1.020× | 8/24 |
| Fibonacci | 0.771× | 0.762–0.785× | 22/24 |
| Sieve | 0.987× | 0.945–1.051× | 16/24 |
| Strings | 0.380× | 0.372–0.386× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 83.96 | 76.19–85.36 | 70.73–113.30 | 120.84 | 78.75 | 40.62 | 146.7% | 85.52 |
| Startup | Tetanus | 232.58 | 216.89–255.26 | 193.48–355.18 | 280.13 | 195.56 | 83.78 | 120.1% | 131.55 |
| Startup | Emit | 87.31 | 82.03–97.58 | 72.98–105.83 | 31.39 | 11.46 | 19.93 | 36.4% | 47.55 |
| Startup | Blood only | 272.56 | 265.79–277.72 | 248.33–331.58 | 356.80 | 253.23 | 102.28 | 133.4% | 133.46 |
| Collatz | Rust | 69.38 | 67.63–74.73 | 66.58–97.63 | 107.63 | 74.27 | 33.76 | 154.3% | 89.31 |
| Collatz | Tetanus | 171.54 | 166.41–186.61 | 162.96–298.91 | 223.88 | 161.43 | 63.56 | 130.9% | 128.34 |
| Collatz | Emit | 90.87 | 80.17–95.41 | 75.46–181.38 | 23.30 | 8.49 | 14.81 | 26.7% | 46.31 |
| Collatz | Blood only | 234.56 | 229.37–261.72 | 223.10–382.22 | 325.52 | 232.88 | 91.69 | 136.3% | 133.81 |
| Fibonacci | Rust | 62.83 | 61.98–63.35 | 60.44–65.36 | 103.03 | 71.45 | 31.35 | 163.7% | 85.51 |
| Fibonacci | Tetanus | 168.21 | 163.50–174.48 | 159.75–199.19 | 223.79 | 162.39 | 61.41 | 133.0% | 127.60 |
| Fibonacci | Emit | 70.20 | 69.04–72.14 | 66.68–79.43 | 20.89 | 7.62 | 13.29 | 30.0% | 46.35 |
| Fibonacci | Blood only | 219.45 | 215.29–235.99 | 209.22–291.48 | 308.88 | 223.38 | 85.50 | 140.5% | 131.59 |
| Sieve | Rust | 72.79 | 71.49–73.80 | 69.60–82.96 | 113.55 | 80.41 | 32.39 | 153.0% | 95.50 |
| Sieve | Tetanus | 152.52 | 151.27–154.88 | 141.72–161.54 | 212.07 | 151.33 | 59.08 | 138.1% | 126.67 |
| Sieve | Emit | 69.71 | 61.83–89.47 | 46.66–172.80 | 20.76 | 7.54 | 13.22 | 30.9% | 44.78 |
| Sieve | Blood only | 203.65 | 196.41–208.86 | 188.75–212.86 | 299.19 | 216.41 | 83.28 | 147.8% | 136.52 |
| Strings | Rust | 101.00 | 100.29–103.02 | 98.37–112.35 | 140.77 | 107.33 | 33.69 | 139.4% | 100.27 |
| Strings | Tetanus | 166.90 | 164.83–175.78 | 160.97–191.04 | 229.64 | 168.61 | 63.78 | 140.7% | 136.25 |
| Strings | Emit | 73.72 | 70.94–79.04 | 68.07–182.35 | 22.55 | 8.05 | 14.51 | 30.2% | 44.69 |
| Strings | Blood only | 221.32 | 218.55–226.24 | 210.95–257.84 | 326.57 | 240.03 | 86.25 | 146.9% | 142.01 |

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
| Startup | Rust | 13.74 | 4.88 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.08 | 5.23 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 561.69 | 291.20 | 1.09 | 182 | 0 | 0 | 67 | 0 |
| Collatz | Tetanus | 599.35 | 292.02 | 1.08 | 175 | 1 | 0 | 67 | 0 |
| Fibonacci | Rust | 1469.00 | 351.32 | 1.09 | 183 | 0 | 0 | 97 | 0 |
| Fibonacci | Tetanus | 1618.36 | 268.97 | 1.08 | 175 | 1 | 0 | 77 | 0 |
| Sieve | Rust | 466.38 | 147.03 | 17.08 | 1208 | 0 | 0 | 40.5 | 0 |
| Sieve | Tetanus | 463.53 | 142.96 | 17.05 | 1201 | 1 | 0 | 52 | 0 |
| Strings | Rust | 1011.52 | 142.88 | 1.09 | 184 | 0 | 0 | 11.5 | 0 |
| Strings | Tetanus | 286.54 | 53.04 | 1.08 | 180 | 1 | 0 | 5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V15.md)
