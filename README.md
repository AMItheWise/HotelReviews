# HotelReviews

HotelReviews is a Python scraper for discovering hotels from OpenStreetMap and extracting review data from Booking.com with Playwright.

The application code lives at the repository root.

## What it does

- Discovers hotels for a given city and country through the OpenStreetMap Overpass API.
- Enriches hotel records with metadata such as address, amenities, map links, and available star data.
- Opens Booking.com pages with Playwright and extracts accessible review data.
- Exports results to CSV and Excel files.

## Repository Layout

```text
run.py
requirements.txt
src/
logs/
output/
scratch/
```

## Requirements

- Python 3.11 or newer
- Google Chrome/Chromium support for Playwright

## Setup

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Install the Playwright browser runtime:

```bash
playwright install chromium
```

## Run

From the repository root:

```bash
python run.py --city "New York" --country "USA" --limit-hotels 20 --max-reviews 50
```

You can also run a smaller test pass:

```bash
python run.py --city "New York" --country "USA" --limit-hotels 5 --max-reviews 10
```

## Output

Generated files are written under `output/`:

- `new_york_hotels.csv`
- `new_york_reviews.csv`
- `new_york_hotel_sample.xlsx`

Logs are written to `logs/scrape.log`.

## Notes

- The scraper is designed to handle blocks and missing data gracefully.
- `scratch/` contains local experimentation and debugging artifacts and is intentionally ignored by git.
- Output and log directories are created automatically at runtime.
