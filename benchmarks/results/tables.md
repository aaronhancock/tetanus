# Tetanus benchmark tables

Started 2026-12-30T04:15:54 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 3.41 | 3.03–3.82 | 2.21–4.77 | 2.32 | 1.10 | 1.26 | 68.0% | 1.58 |
| Startup | Tetanus | 3.64 | 3.28–4.09 | 2.31–5.42 | 2.58 | 1.16 | 1.42 | 69.8% | 1.52 |
| Collatz | Rust | 76.95 | 75.63–81.12 | 74.40–102.17 | 74.68 | 72.89 | 1.75 | 97.3% | 1.58 |
| Collatz | Tetanus | 76.73 | 75.26–78.65 | 73.78–94.83 | 74.27 | 72.67 | 1.80 | 97.3% | 1.47 |
| Fibonacci | Rust | 94.75 | 90.24–100.90 | 87.44–143.74 | 91.83 | 89.66 | 1.83 | 97.7% | 1.58 |
| Fibonacci | Tetanus | 73.96 | 71.30–80.03 | 68.07–173.78 | 72.02 | 70.46 | 1.17 | 97.5% | 1.47 |
| Sieve | Rust | 46.00 | 42.36–48.99 | 39.92–64.52 | 43.81 | 41.14 | 2.67 | 96.2% | 17.59 |
| Sieve | Tetanus | 46.22 | 42.02–52.28 | 39.46–87.94 | 43.64 | 41.30 | 2.37 | 95.5% | 17.48 |
| Strings | Rust | 37.01 | 36.41–37.47 | 35.92–40.69 | 36.47 | 35.74 | 0.77 | 98.5% | 1.59 |
| Strings | Tetanus | 18.81 | 18.41–19.20 | 18.10–20.27 | 18.24 | 17.56 | 0.67 | 97.1% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 1.033× | 0.957–1.289× | 8/24 |
| Collatz | 0.988× | 0.964–1.020× | 14/24 |
| Fibonacci | 0.790× | 0.767–0.826× | 23/24 |
| Sieve | 0.996× | 0.950–1.121× | 12/24 |
| Strings | 0.506× | 0.500–0.513× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 104.52 | 97.45–118.43 | 92.58–192.58 | 134.59 | 85.70 | 46.34 | 128.0% | 85.80 |
| Startup | Tetanus | 407.21 | 354.52–471.78 | 296.48–586.58 | 386.89 | 253.42 | 134.91 | 102.5% | 132.26 |
| Startup | Emit | 124.46 | 105.69–137.06 | 101.89–331.92 | 36.37 | 12.16 | 24.36 | 30.6% | 47.45 |
| Startup | Blood only | 382.80 | 347.42–405.74 | 327.20–440.20 | 391.91 | 267.24 | 127.35 | 105.5% | 132.98 |
| Collatz | Rust | 88.33 | 75.72–120.23 | 65.96–152.99 | 123.31 | 80.21 | 42.60 | 134.4% | 89.66 |
| Collatz | Tetanus | 384.85 | 333.82–448.36 | 285.38–452.19 | 372.38 | 242.11 | 125.14 | 95.8% | 134.65 |
| Collatz | Emit | 145.14 | 112.76–166.56 | 91.15–182.82 | 27.50 | 9.18 | 18.25 | 21.5% | 46.48 |
| Collatz | Blood only | 302.22 | 278.87–373.31 | 240.35–801.29 | 359.61 | 247.20 | 109.46 | 112.3% | 131.65 |
| Fibonacci | Rust | 67.94 | 63.11–91.14 | 59.83–107.42 | 105.27 | 68.74 | 35.59 | 145.3% | 85.58 |
| Fibonacci | Tetanus | 335.02 | 293.80–390.46 | 268.73–493.23 | 336.19 | 224.96 | 106.41 | 100.4% | 137.09 |
| Fibonacci | Emit | 154.72 | 107.40–191.24 | 96.78–253.89 | 26.37 | 8.63 | 17.53 | 17.9% | 46.32 |
| Fibonacci | Blood only | 263.31 | 243.96–366.26 | 223.84–412.43 | 311.45 | 220.01 | 90.98 | 111.6% | 132.33 |
| Sieve | Rust | 82.23 | 79.80–86.78 | 74.08–159.42 | 119.34 | 80.27 | 38.46 | 144.7% | 95.55 |
| Sieve | Tetanus | 283.79 | 263.63–304.53 | 255.28–392.58 | 336.80 | 228.85 | 107.96 | 119.6% | 133.31 |
| Sieve | Emit | 112.49 | 108.83–115.35 | 102.14–212.20 | 25.83 | 8.57 | 17.28 | 22.8% | 44.80 |
| Sieve | Blood only | 286.88 | 239.97–344.90 | 234.30–393.35 | 325.74 | 229.76 | 95.98 | 118.6% | 132.30 |
| Strings | Rust | 110.61 | 103.46–128.90 | 95.77–163.46 | 148.19 | 111.84 | 38.30 | 132.4% | 100.23 |
| Strings | Tetanus | 293.91 | 273.14–319.93 | 258.06–324.16 | 364.86 | 251.62 | 112.97 | 124.3% | 141.62 |
| Strings | Emit | 119.17 | 111.79–122.15 | 93.99–151.50 | 23.95 | 8.41 | 15.51 | 21.1% | 44.62 |
| Strings | Blood only | 248.63 | 236.15–258.69 | 229.91–286.31 | 321.93 | 234.44 | 88.19 | 132.8% | 141.95 |

## File sizes in bytes

File size change compares the original executables. Stripped sizes come from copies processed with the system strip tool. Code is the Mach-O __text section when available.

| Workload | .rs | .blood | Rust | Tetanus | Rust stripped | Tetanus stripped | Rust code | Tetanus code | File size change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | 345 | 1,033 | 441,400 | 152,308 | 336,264 | 152,328 | 215,592 | 95,568 | -65.5% |
| Collatz | 347 | 702 | 441,320 | 152,308 | 336,232 | 152,312 | 215,636 | 92,944 | -65.5% |
| Fibonacci | 161 | 497 | 441,176 | 152,308 | 336,184 | 152,312 | 215,492 | 92,880 | -65.5% |
| Sieve | 371 | 732 | 441,144 | 152,420 | 336,184 | 152,424 | 215,836 | 100,304 | -65.4% |
| Strings | 331 | 890 | 442,424 | 168,852 | 336,264 | 168,856 | 217,744 | 109,392 | -61.8% |

## Native process counters

On macOS the first three columns after Path come from four additional time -l launches per side. An em dash marks an unavailable counter. The other columns use the main run samples.

| Program | Path | M instructions | M cycles | Footprint (MiB) | Reclaims | Page faults | Voluntary switches | Involuntary switches | Swaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 15.65 | 8.98 | 1.09 | 184 | 0 | 0 | 25 | 0 |
| Startup | Tetanus | 14.22 | 10.06 | 1.09 | 180 | 1 | 0 | 21.5 | 0 |
| Collatz | Rust | 564.60 | 295.84 | 1.09 | 185 | 0 | 0 | 299.5 | 0 |
| Collatz | Tetanus | 607.44 | 305.16 | 1.08 | 175 | 1 | 0 | 299.5 | 0 |
| Fibonacci | Rust | 1470.59 | 350.89 | 1.09 | 184 | 0 | 0 | 359 | 0 |
| Fibonacci | Tetanus | 1619.20 | 274.09 | 1.08 | 175 | 1 | 0 | 119.5 | 0 |
| Sieve | Rust | 467.61 | 164.28 | 17.09 | 1210 | 0 | 0 | 172 | 0 |
| Sieve | Tetanus | 465.37 | 169.38 | 17.05 | 1201 | 1 | 0 | 175.5 | 0 |
| Strings | Rust | 1011.51 | 143.28 | 1.09 | 186 | 0 | 0 | 12 | 0 |
| Strings | Tetanus | 436.09 | 72.87 | 1.09 | 181 | 1 | 0 | 7.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../REPORT.md)
