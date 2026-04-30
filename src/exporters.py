import pandas as pd
import logging
import os
from typing import List
from .models import HotelRecord, ReviewRecord
from .config import HOTELS_CSV, REVIEWS_CSV, COMBINED_XLSX

logger = logging.getLogger(__name__)

def get_processed_hotel_ids() -> set:
    if HOTELS_CSV.exists() and os.path.getsize(HOTELS_CSV) > 0:
        try:
            df = pd.read_csv(HOTELS_CSV)
            if 'hotel_id' in df.columns:
                return set(df['hotel_id'].dropna().astype(str).tolist())
        except Exception as e:
            logger.warning(f"Could not read existing hotels CSV for resuming: {e}")
    return set()

def export_data(hotels: List[HotelRecord], reviews: List[ReviewRecord]):
    """
    Exports the collected data to CSV and XLSX formats.
    Merges with existing data if present.
    Performs deduplication before exporting.
    """
    logger.info("Starting data export...")
    
    # Convert to DataFrames
    df_hotels = pd.DataFrame([h.model_dump() for h in hotels]) if hotels else pd.DataFrame(columns=HotelRecord.model_fields.keys())
    df_reviews = pd.DataFrame([r.model_dump() for r in reviews]) if reviews else pd.DataFrame(columns=ReviewRecord.model_fields.keys())
    
    # Load existing and merge
    if HOTELS_CSV.exists() and os.path.getsize(HOTELS_CSV) > 0:
        try:
            existing_hotels = pd.read_csv(HOTELS_CSV)
            df_hotels = pd.concat([existing_hotels, df_hotels], ignore_index=True)
        except Exception as e:
            logger.error(f"Error reading existing hotels: {e}")
            
    if REVIEWS_CSV.exists() and os.path.getsize(REVIEWS_CSV) > 0:
        try:
            existing_reviews = pd.read_csv(REVIEWS_CSV)
            df_reviews = pd.concat([existing_reviews, df_reviews], ignore_index=True)
        except Exception as e:
            logger.error(f"Error reading existing reviews: {e}")

    if df_hotels.empty:
        logger.warning("No hotels to export.")
        return
        
    # Deduplicate hotels (by hotel_id)
    initial_hotel_count = len(df_hotels)
    df_hotels = df_hotels.drop_duplicates(subset=['hotel_id'], keep='last')
    if len(df_hotels) < initial_hotel_count:
        logger.info(f"Deduplicated {initial_hotel_count - len(df_hotels)} hotels.")
        
    # Deduplicate reviews (by review_id)
    if not df_reviews.empty:
        initial_review_count = len(df_reviews)
        df_reviews = df_reviews.drop_duplicates(subset=['review_id'], keep='last')
        if len(df_reviews) < initial_review_count:
            logger.info(f"Deduplicated {initial_review_count - len(df_reviews)} reviews.")
            
    # Export CSVs
    logger.info(f"Exporting {len(df_hotels)} total hotels to {HOTELS_CSV}")
    df_hotels.to_csv(HOTELS_CSV, index=False)
    
    logger.info(f"Exporting {len(df_reviews)} total reviews to {REVIEWS_CSV}")
    df_reviews.to_csv(REVIEWS_CSV, index=False)
    
    # Export combined XLSX
    logger.info(f"Exporting combined data to {COMBINED_XLSX}")
    try:
        with pd.ExcelWriter(COMBINED_XLSX, engine='openpyxl') as writer:
            df_hotels.to_excel(writer, sheet_name='Hotels', index=False)
            df_reviews.to_excel(writer, sheet_name='Reviews', index=False)
    except Exception as e:
        logger.error(f"Error writing to XLSX (it might be open in another program): {e}")
        
    logger.info("Data export complete.")
