import logging
import requests
import time
import urllib.parse
from typing import List
from bs4 import BeautifulSoup
from .base import ReviewSource
from ..models import HotelRecord, ReviewRecord
from ..utils import generate_id_from_string
from ..config import HEADERS, MIN_DELAY_SECONDS, MAX_DELAY_SECONDS
from ..normalizers import normalize_date, normalize_score_0_10
import random

logger = logging.getLogger(__name__)

class YelpReviewSource(ReviewSource):
    """
    Attempts to search and scrape Yelp for a given hotel.
    Handles blocks gracefully as per requirements.
    """
    
    def _delay(self):
        time.sleep(random.uniform(MIN_DELAY_SECONDS, MAX_DELAY_SECONDS))
        
    def find_hotel_review_page(self, hotel: HotelRecord) -> str | None:
        """Search Yelp for the hotel using their public search."""
        query = f"{hotel.hotel_name} {hotel.city}".strip()
        encoded_query = urllib.parse.quote(query)
        search_url = f"https://www.yelp.com/search?find_desc={encoded_query}&find_loc={urllib.parse.quote(hotel.city)}"
        
        try:
            self._delay()
            resp = requests.get(search_url, headers=HEADERS, timeout=10)
            if resp.status_code != 200:
                logger.warning(f"Yelp search failed with status {resp.status_code}")
                return None
                
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # Look for business links. Yelp structure changes often.
            # A common pattern is links starting with /biz/
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if href.startswith("/biz/") and not "hrid=" in href:
                    # Found a likely business page
                    # Ensure no query params to get clean URL
                    clean_path = href.split("?")[0]
                    return f"https://www.yelp.com{clean_path}"
                    
        except Exception as e:
            logger.error(f"Error searching Yelp for {hotel.hotel_name}: {e}")
            
        return None

    def extract_reviews(self, hotel: HotelRecord, max_reviews: int) -> List[ReviewRecord]:
        logger.info(f"Extracting reviews for {hotel.hotel_name} from Yelp...")
        biz_url = self.find_hotel_review_page(hotel)
        
        if not biz_url:
            logger.info(f"Could not find a Yelp page for {hotel.hotel_name}. Skipping reviews.")
            hotel.extraction_notes += " | Yelp page not found."
            return []
            
        logger.info(f"Found Yelp page: {biz_url}")
        
        reviews = []
        try:
            self._delay()
            resp = requests.get(biz_url, headers=HEADERS, timeout=10)
            
            if resp.status_code == 403 or "captcha" in resp.text.lower():
                logger.warning(f"Blocked by Yelp (403 or Captcha) for {biz_url}. Stopping review extraction.")
                hotel.extraction_notes += " | Yelp blocked access."
                return []
                
            if resp.status_code != 200:
                logger.warning(f"Yelp page request failed with status {resp.status_code}")
                return []
                
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # This logic targets common review containers.
            # NOTE: Yelp uses highly obfuscated CSS classes (e.g. 'css-1p9ibgf').
            # We will use broader heuristics to grab list items that look like reviews.
            review_elements = soup.find_all("li")
            
            for el in review_elements:
                # A review typically has a date, a rating, and text.
                text_el = el.find("p", class_=lambda c: c and c.startswith("comment"))
                if not text_el:
                    # Alternative approach: just look for a generic span containing a lot of text
                    text_els = el.find_all("span", lang="en")
                    if not text_els:
                        continue
                    text_el = text_els[0]
                    
                body_text = text_el.get_text(strip=True)
                if len(body_text) < 20:
                    continue # Too short to be a meaningful review
                    
                # Look for a date
                date_str = "unknown"
                date_span = el.find("span", text=lambda t: t and ("202" in t or "201" in t))
                if date_span:
                    date_str = date_span.get_text(strip=True)
                    
                # Look for rating
                rating = "unknown"
                rating_div = el.find("div", {"role": "img"})
                if rating_div and rating_div.get("aria-label"):
                    # e.g., "4 out of 5 stars"
                    rating = rating_div.get("aria-label")
                    
                # Look for reviewer name
                reviewer = "unknown"
                name_a = el.find("a", href=lambda h: h and h.startswith("/user_details"))
                if name_a:
                    reviewer = name_a.get_text(strip=True)
                    
                normalized_score = normalize_score_0_10(rating)
                clean_date = normalize_date(date_str)
                
                rev_id = generate_id_from_string(f"yelp_{hotel.hotel_id}_{reviewer}_{clean_date}_{body_text[:20]}")
                
                record = ReviewRecord(
                    review_id=rev_id,
                    hotel_id=hotel.hotel_id,
                    hotel_name=hotel.hotel_name,
                    city=hotel.city,
                    reviewer_name=reviewer,
                    review_date=clean_date,
                    review_score_raw=rating,
                    review_score_type="stars (out of 5)",
                    review_score_normalized_0_10=normalized_score,
                    review_title="unknown",
                    review_body=body_text[:100] + "..." if len(body_text) > 100 else body_text,
                    full_text_comment=body_text,
                    source_website="Yelp",
                    source_url=biz_url,
                    extraction_notes="Heuristic parsing used"
                )
                reviews.append(record)
                
                if len(reviews) >= max_reviews:
                    break
                    
            logger.info(f"Extracted {len(reviews)} reviews from Yelp for {hotel.hotel_name}.")
            return reviews
            
        except Exception as e:
            logger.error(f"Error extracting reviews from Yelp for {hotel.hotel_name}: {e}")
            hotel.extraction_notes += f" | Yelp extract error: {str(e)}"
            return reviews
