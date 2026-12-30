# Tetanus benchmark tables

Started 2026-12-30T17:39:34 UTC · arm64 · Darwin 27.3

Each program has 24 measured launches per compiler and 8 samples per build path. The first 2 rounds of each phase were discarded. Times are in milliseconds. Each column reports its own median, so the user and system values may not add up to the displayed CPU time. CPU use is relative to one core.

## Running the native executables

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 1.19 | 1.17–1.24 | 1.14–1.38 | 0.88 | 0.51 | 0.36 | 73.4% | 1.56 |
| Startup | Tetanus | 1.18 | 1.16–1.24 | 1.11–1.41 | 0.86 | 0.47 | 0.39 | 73.1% | 1.52 |
| Collatz | Rust | 81.05 | 78.53–89.10 | 74.32–104.40 | 78.58 | 76.92 | 2.23 | 95.8% | 1.56 |
| Collatz | Tetanus | 86.17 | 80.09–90.97 | 75.61–103.50 | 81.69 | 78.67 | 2.67 | 95.0% | 1.47 |
| Fibonacci | Rust | 95.71 | 93.29–98.90 | 89.38–124.74 | 93.34 | 92.09 | 1.29 | 98.1% | 1.56 |
| Fibonacci | Tetanus | 73.31 | 71.44–75.16 | 70.61–123.27 | 71.89 | 70.72 | 1.03 | 98.7% | 1.47 |
| Sieve | Rust | 77.85 | 69.26–81.48 | 55.53–120.23 | 71.52 | 68.34 | 3.72 | 96.1% | 17.58 |
| Sieve | Tetanus | 80.27 | 67.84–87.74 | 57.94–114.93 | 72.41 | 67.65 | 4.02 | 94.7% | 17.48 |
| Strings | Rust | 38.11 | 37.85–39.18 | 37.17–45.04 | 37.36 | 36.52 | 0.83 | 98.1% | 1.59 |
| Strings | Tetanus | 14.49 | 14.32–14.79 | 14.05–15.70 | 13.88 | 13.06 | 0.75 | 95.6% | 1.52 |

## Paired elapsed times

The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor Tetanus. The middle 50% describes the observed spread of paired ratios.

| Workload | Median ratio | Middle 50% | Tetanus finished first |
| --- | ---: | ---: | ---: |
| Startup | 0.991× | 0.962–1.014× | 14/24 |
| Collatz | 1.014× | 0.988–1.071× | 9/24 |
| Fibonacci | 0.764× | 0.728–0.795× | 23/24 |
| Sieve | 1.018× | 0.903–1.205× | 11/24 |
| Strings | 0.377× | 0.371–0.384× | 24/24 |

## Building from source

Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from Rust and writes checked Blood source. Blood only builds an existing translation. Each path was timed separately. Tetanus builds skip the separate emit-and-check command.

| Workload | Path | Wall | Middle 50% | Range | CPU | User | System | CPU use | Peak RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup | Rust | 65.77 | 65.03–69.37 | 63.53–76.35 | 106.08 | 71.98 | 31.96 | 160.2% | 85.93 |
| Startup | Tetanus | 180.42 | 175.93–189.80 | 172.45–315.45 | 277.01 | 210.95 | 65.94 | 154.6% | 139.16 |
| Startup | Emit | 77.91 | 71.36–84.53 | 69.29–86.65 | 24.75 | 9.42 | 15.33 | 33.1% | 47.68 |
| Startup | Blood only | 217.34 | 210.92–220.62 | 203.43–242.09 | 305.00 | 219.26 | 86.09 | 141.4% | 133.76 |
| Collatz | Rust | 71.75 | 65.72–81.19 | 64.30–133.09 | 110.70 | 75.35 | 33.35 | 147.0% | 89.73 |
| Collatz | Tetanus | 196.10 | 183.42–231.47 | 176.23–285.27 | 289.43 | 218.08 | 74.37 | 146.2% | 137.15 |
| Collatz | Emit | 74.39 | 72.07–79.16 | 69.44–91.94 | 26.01 | 8.66 | 17.36 | 32.8% | 46.38 |
| Collatz | Blood only | 235.53 | 215.64–269.62 | 203.82–322.59 | 317.42 | 225.55 | 91.87 | 137.5% | 135.63 |
| Fibonacci | Rust | 66.10 | 65.21–67.78 | 63.32–80.79 | 101.98 | 67.03 | 33.60 | 151.1% | 85.66 |
| Fibonacci | Tetanus | 196.48 | 192.34–201.84 | 188.59–213.25 | 302.47 | 225.34 | 72.98 | 152.8% | 136.70 |
| Fibonacci | Emit | 68.33 | 66.48–72.49 | 62.24–76.47 | 24.06 | 8.13 | 16.04 | 35.8% | 46.26 |
| Fibonacci | Blood only | 227.46 | 221.91–235.11 | 216.31–247.08 | 325.88 | 233.32 | 91.54 | 145.0% | 135.88 |
| Sieve | Rust | 114.78 | 102.53–139.34 | 74.64–141.83 | 142.68 | 94.87 | 47.27 | 126.0% | 95.13 |
| Sieve | Tetanus | 304.35 | 290.95–340.19 | 216.23–479.69 | 369.12 | 265.44 | 104.51 | 121.8% | 141.09 |
| Sieve | Emit | 101.15 | 96.13–117.11 | 87.96–146.38 | 36.13 | 9.71 | 26.46 | 33.1% | 44.90 |
| Sieve | Blood only | 340.62 | 314.14–368.32 | 231.64–397.08 | 380.95 | 263.66 | 120.34 | 112.9% | 135.98 |
| Strings | Rust | 120.46 | 114.42–129.62 | 108.23–202.07 | 155.50 | 117.04 | 40.19 | 132.0% | 100.83 |
| Strings | Tetanus | 266.00 | 235.77–291.40 | 218.72–345.18 | 371.83 | 281.92 | 90.88 | 144.1% | 150.52 |
| Strings | Emit | 73.49 | 65.81–81.86 | 55.74–94.88 | 27.53 | 9.14 | 18.39 | 38.9% | 44.70 |
| Strings | Blood only | 272.70 | 249.08–318.97 | 231.85–460.77 | 371.81 | 270.16 | 105.45 | 135.3% | 140.17 |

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
| Startup | Rust | 13.71 | 4.33 | 1.09 | 182 | 0 | 0 | 3 | 0 |
| Startup | Tetanus | 13.03 | 4.29 | 1.09 | 180 | 1 | 0 | 3 | 0 |
| Collatz | Rust | 561.18 | 291.55 | 1.09 | 182 | 0 | 0 | 573 | 0 |
| Collatz | Tetanus | 602.29 | 294.77 | 1.08 | 175 | 1 | 0 | 631.5 | 0 |
| Fibonacci | Rust | 1470.31 | 349.86 | 1.09 | 183 | 0 | 0 | 138 | 0 |
| Fibonacci | Tetanus | 1619.44 | 273.92 | 1.08 | 175 | 1 | 0 | 55.5 | 0 |
| Sieve | Rust | 468.63 | 237.47 | 17.08 | 1208 | 0 | 0 | 66 | 0 |
| Sieve | Tetanus | 465.67 | 235.29 | 17.05 | 1201 | 1 | 0 | 87 | 0 |
| Strings | Rust | 1012.28 | 146.04 | 1.08 | 184 | 0 | 0 | 30.5 | 0 |
| Strings | Tetanus | 286.64 | 56.41 | 1.08 | 180 | 1 | 0 | 14.5 | 0 |

[Source measurements](samples.json) · [Metric summary](summary.csv) · [Analysis](../V06.md)
