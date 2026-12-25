# Data sources

All data is open data from [Data Dubai](https://data.dubai) (Roads and Transport Authority and Dubai Data and Statistics Establishment), downloaded on 25 December 2026. The raw files are not stored in this repository; download them from the links below and save them in `data/raw/` under the file names shown.

| File in `data/raw/` | Original file name | Dataset | Publisher |
|---|---|---|---|
| `ridership_trips_0001.csv` | metro_ridership_2026-07-21_18-21-58_0001.csv | [Dubai Metro Ridership](https://data.dubai/en/l/466403) (part 1) | RTA |
| `stations.csv` | metro_stations_2026-12-24_00-53-09_0001.csv | [Dubai Metro Stations](https://data.dubai/en/l/466421) | RTA |
| `lines.csv` | metro_lines_2026-12-21_15-53-36_0001.csv | [Dubai Metro Lines](https://data.dubai/en/l/466383) | RTA |
| `official_ridership_red_line.csv` | Number_of_Metro_Ridership_by_Station-Red_Line_2026-12-25.csv | [Number of Metro Ridership by Station: Red Line](https://data.dubai/en/e/statistic/35681/726542) | DDSE |
| `official_ridership_green_line.csv` | Number_of_Metro_Ridership_by_Station-Green_Line_2026-12-25.csv | [Number of Metro Ridership by Station: Green Line](https://data.dubai/en/e/statistic/35681/726528) | DDSE |
| `official_ridership_by_line.csv` | Number_of_Metro_Ridership_by_Lines_2026-12-25.csv | [Number of Metro Ridership by Lines](https://data.dubai/en/e/statistic/35681/726514) | DDSE |
| `train_trips.csv` | Number_of_Metro_and_Tram_Trips_2026-12-25.csv | [Number of Metro and Tram Trips](https://data.dubai/en/e/statistic/35681/726668) | DDSE |
| `station_trips_monthly.csv` | metro_passengers_trips_by_station_monthly_2026-09-28_15-39-35_0001.csv | [Metro Passengers Trips by Station: Monthly](https://data.dubai/en/l/466393) | RTA |
| `capacity.csv` | dubai_metro_and_tram_capacity_2025-11-05_19-05-52_0001.csv | [Dubai Metro and Tram Capacity](https://data.dubai/en/l/463022) | RTA |

## Reference files (made in this project)

| File | What it holds |
|---|---|
| `data/reference/station_aliases.csv` | Raw station name + line → one station name (resolves renames 2017–2026) |
| `data/reference/station_current_names.csv` | Station → current official name and the official file's station title |

## Notes and limitations

- The trip-level file is a **sample** of card taps, not every tap. Use it for patterns and shares (where, when, who), and the official DDSE files for totals (how many).
- Each row is one tap (check-in or check-out). There is no card ID, so taps cannot be linked into full trips.
- About 56% of taps have no real time (`00:00:00`); hourly analysis uses only taps with a real time.
