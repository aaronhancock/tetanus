# Tetanus benchmark tables

Started 2026-12-31T02:42:29 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.44 | 1.39–1.51 | 1.29–2.69 | 1.04 | 0.58 | 0.45 | 71.2% | 1.55 |
| Startup | Tetanus | 1.47 | 1.41–1.61 | 1.31–2.46 | 1.08 | 0.55 | 0.51 | 71.9% | 1.50 |
| Collatz | Rust | 72.47 | 71.30–74.76 | 70.34–84.66 | 71.89 | 71.20 | 0.75 | 99.2% | 1.55 |
| Collatz | Tetanus | 73.46 | 72.13–74.68 | 71.20–79.99 | 72.89 | 72.06 | 0.76 | 99.2% | 1.47 |
| Fibonacci | Rust | 88.00 | 86.76–90.13 | 85.27–111.87 | 87.46 | 86.67 | 0.72 | 99.3% | 1.55 |
| Fibonacci | Tetanus | 68.26 | 67.93–69.69 | 66.66–90.05 | 67.73 | 67.05 | 0.70 | 99.2% | 1.47 |
| Sieve | Rust | 40.71 | 39.52–42.47 | 38.03–69.55 | 39.45 | 37.43 | 1.95 | 96.9% | 17.56 |
| Sieve | Tetanus | 40.47 | 39.62–43.76 | 37.32–50.46 | 39.32 | 37.33 | 2.00 | 96.7% | 17.48 |
| Strings | Rust | 53.98 | 46.89–59.39 | 40.56–72.51 | 50.16 | 48.11 | 2.02 | 94.0% | 1.59 |
| Strings | Tetanus | 18.77 | 16.62–20.83 | 14.87–24.16 | 16.83 | 15.27 | 1.49 | 92.3% | 1.53 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.996× | 0.950–1.101× | 12/24 |
| Collatz | 1.011× | 1.006–1.016× | 4/24 |
| Fibonacci | 0.778× | 0.763–0.792× | 23/24 |
| Sieve | 1.004× | 0.976–1.049× | 11/24 |
| Strings | 0.357× | 0.326–0.382× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 70.31 | 68.12–70.74 | 60.23–72.14 | 111.08 | 76.39 | 35.51 | 160.1% | 85.86 |
| Startup | Tetanus | 177.24 | 170.91–196.87 | 161.84–229.04 | 242.45 | 173.89 | 70.16 | 134.7% | 131.62 |
| Startup | Emit | 72.42 | 70.01–74.42 | 67.78–76.53 | 27.59 | 10.31 | 17.61 | 39.3% | 47.73 |
| Startup | Blood only | 225.09 | 215.15–227.42 | 204.75–244.82 | 323.05 | 229.45 | 93.24 | 146.1% | 135.40 |
| Collatz | Rust | 64.39 | 63.39–68.61 | 61.85–72.53 | 106.17 | 75.70 | 31.04 | 162.4% | 89.67 |
| Collatz | Tetanus | 163.81 | 157.54–171.66 | 152.61–185.28 | 215.73 | 154.72 | 61.01 | 131.0% | 128.85 |
| Collatz | Emit | 69.80 | 66.82–71.85 | 64.16–79.11 | 21.65 | 7.96 | 13.74 | 32.0% | 46.41 |
| Collatz | Blood only | 216.12 | 206.08–220.73 | 199.90–240.55 | 312.76 | 221.09 | 88.36 | 145.4% | 138.52 |
| Fibonacci | Rust | 63.60 | 60.83–66.54 | 57.43–103.27 | 100.35 | 69.61 | 32.71 | 160.8% | 85.45 |
| Fibonacci | Tetanus | 169.85 | 163.66–178.07 | 153.46–228.44 | 226.13 | 160.98 | 65.30 | 130.7% | 128.52 |
| Fibonacci | Emit | 69.80 | 65.86–71.07 | 63.99–75.07 | 22.34 | 7.82 | 14.51 | 33.7% | 46.21 |
| Fibonacci | Blood only | 206.19 | 201.13–231.14 | 197.19–291.97 | 296.55 | 213.11 | 85.95 | 144.3% | 138.41 |
| Sieve | Rust | 76.59 | 73.11–81.04 | 68.67–87.80 | 117.78 | 84.85 | 35.46 | 154.5% | 95.34 |
| Sieve | Tetanus | 156.89 | 151.10–167.03 | 148.18–186.20 | 211.99 | 151.16 | 61.32 | 135.4% | 127.30 |
| Sieve | Emit | 69.52 | 66.82–72.04 | 63.85–88.08 | 23.19 | 7.88 | 15.28 | 33.3% | 44.91 |
| Sieve | Blood only | 215.27 | 201.92–230.90 | 199.75–261.78 | 312.70 | 221.45 | 89.93 | 144.2% | 138.20 |
| Strings | Rust | 137.93 | 123.51–172.17 | 106.90–178.39 | 177.04 | 130.75 | 46.28 | 127.7% | 100.21 |
| Strings | Tetanus | 217.30 | 202.91–246.29 | 175.05–329.74 | 271.97 | 190.17 | 83.20 | 130.1% | 136.91 |
| Strings | Emit | 77.10 | 72.90–80.92 | 68.30–91.80 | 28.94 | 9.68 | 19.50 | 37.5% | 44.82 |
| Strings | Blood only | 279.51 | 268.67–373.01 | 248.78–386.46 | 393.58 | 273.77 | 119.81 | 140.2% | 144.38 |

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
| Startup | Rust | 13.76 | 4.98 | 1.09 | 181 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.14 | 4.94 | 1.09 | 179 | 1 | 0 | 5 | 0 |
| Collatz | Rust | 562.78 | 293.53 | 1.09 | 181 | 0 | 0 | 17 | 0 |
| Collatz | Tetanus | 602.03 | 295.43 | 1.09 | 175 | 1 | 0 | 15 | 0 |
| Fibonacci | Rust | 1475.49 | 371.54 | 1.09 | 181 | 0 | 0 | 15.5 | 0 |
| Fibonacci | Tetanus | 1622.70 | 283.00 | 1.09 | 175 | 1 | 0 | 10.5 | 0 |
| Sieve | Rust | 470.64 | 198.31 | 17.08 | 1207 | 0 | 0 | 99 | 0 |
| Sieve | Tetanus | 467.48 | 182.95 | 17.06 | 1201 | 1 | 0 | 106.5 | 0 |
| Strings | Rust | 1013.08 | 151.23 | 1.11 | 184 | 0 | 0 | 269 | 0 |
| Strings | Tetanus | 286.88 | 55.02 | 1.11 | 181 | 1 | 0 | 90 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V22.md)
