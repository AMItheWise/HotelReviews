import argparse
import logging
import sys
from src.sources import OverpassHotelDiscovery, BookingReviewSource
from src.exporters import export_data, get_processed_hotel_ids
from src.config import LOGS_DIR

def setup_logging():
    # Handle Windows console encoding errors for international characters
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')

    log_file = LOGS_DIR / "scrape.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    parser = argparse.ArgumentParser(description="Hotel and Review Data Extraction Test Prototype")
    parser.add_argument("--city", type=str, required=True, help="City to search for hotels")
    parser.add_argument("--country", type=str, required=True, help="Country of the city")
    parser.add_argument("--limit-hotels", type=int, default=10000, help="Maximum number of hotels to discover")
    parser.add_argument("--max-reviews", type=int, default=500, help="Maximum number of reviews to extract per hotel")
    
    args = parser.parse_args()
    
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("===========================================")
    logger.info(f"Starting extraction test for {args.city}, {args.country}")
    logger.info(f"Limits: {args.limit_hotels} hotels, {args.max_reviews} reviews per hotel")
    logger.info("===========================================")
    
    # 1. Discover hotels
    discovery_source = OverpassHotelDiscovery()
    hotels = discovery_source.search_hotels(args.city, args.country, args.limit_hotels)
    
    if not hotels:
        logger.error("No hotels discovered. Exiting.")
        return
        
    # Check for existing data
    processed_ids = get_processed_hotel_ids()
    if processed_ids:
        logger.info(f"Found {len(processed_ids)} already processed hotels. Resuming from where left off...")
        
    hotels_to_process = [h for h in hotels if h.hotel_id not in processed_ids]
    
    if not hotels_to_process:
        logger.info("All discovered hotels have already been processed. Nothing left to do!")
        return
        
    logger.info(f"{len(hotels_to_process)} hotels left to process.")
        
    # 2. Extract reviews
    review_source = BookingReviewSource()
    processed_new_hotels = []
    all_reviews = []
    
    from tqdm import tqdm
    
    try:
        for hotel in tqdm(hotels_to_process, desc="Extracting Reviews"):
            try:
                reviews = review_source.extract_reviews(hotel, args.max_reviews)
                all_reviews.extend(reviews)
                processed_new_hotels.append(hotel)
            except Exception as e:
                logger.error(f"Unexpected error processing reviews for {hotel.hotel_name}: {e}")
                hotel.extraction_notes += f" | Fatal error: {str(e)}"
                processed_new_hotels.append(hotel)
    except KeyboardInterrupt:
        logger.warning("\nScraping cancelled by user (Ctrl+C). Saving progress before exiting...")
        
    # 3. Export Data
    if processed_new_hotels:
        export_data(processed_new_hotels, all_reviews)
    else:
        logger.info("No new hotels were processed during this run.")
        
    logger.info("===========================================")
    logger.info(f"Extraction stopped. Newly processed hotels: {len(processed_new_hotels)}, Newly fetched reviews: {len(all_reviews)}")
    logger.info("===========================================")

if __name__ == "__main__":
    main()
