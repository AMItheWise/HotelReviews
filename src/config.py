import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.parent
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)
LOGS_DIR.mkdir(exist_ok=True, parents=True)

# File paths
HOTELS_CSV = OUTPUT_DIR / "new_york_hotels.csv"
REVIEWS_CSV = OUTPUT_DIR / "new_york_reviews.csv"
COMBINED_XLSX = OUTPUT_DIR / "new_york_hotel_sample.xlsx"

# Request settings
USER_AGENT = "HotelExtractionTestBot/1.0 (+https://example.org/scraper-test)"
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Rate limiting
MIN_DELAY_SECONDS = 2
MAX_DELAY_SECONDS = 5
