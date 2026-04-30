import logging
import time
import random
import urllib.parse
from typing import List
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from .base import ReviewSource
from ..models import HotelRecord, ReviewRecord
from ..utils import generate_id_from_string
from ..config import USER_AGENT
from ..normalizers import normalize_date, normalize_score_0_10

logger = logging.getLogger(__name__)

class PlaywrightReviewSource(ReviewSource):
    """
    Uses Playwright to execute JavaScript and potentially bypass simple 403 bot blocks
    that target basic HTTP request libraries like requests.
    """

    def extract_reviews(self, hotel: HotelRecord, max_reviews: int) -> List[ReviewRecord]:
        logger.info(f"Extracting reviews for {hotel.hotel_name} using Playwright...")
        
        query = f"{hotel.hotel_name} {hotel.city}".strip()
        encoded_query = urllib.parse.quote(query)
        search_url = f"https://www.yelp.com/search?find_desc={encoded_query}&find_loc={urllib.parse.quote(hotel.city)}"
        
        reviews = []
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(user_agent=USER_AGENT)
                page = context.new_page()
                
                logger.info(f"Navigating to {search_url}")
                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                
                # Try to find a business link
                time.sleep(random.uniform(2, 4))
                biz_url = None
                links = page.locator("a[href^='/biz/']").all()
                for link in links:
                    href = link.get_attribute("href")
                    if href and not "hrid=" in href:
                        clean_path = href.split("?")[0]
                        biz_url = f"https://www.yelp.com{clean_path}"
                        break
                        
                if not biz_url:
                    logger.warning(f"Could not find a Yelp page for {hotel.hotel_name} via Playwright.")
                    hotel.extraction_notes += " | Yelp page not found."
                    browser.close()
                    return []
                    
                logger.info(f"Found Yelp page: {biz_url}")
                
                page.goto(biz_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(random.uniform(3, 5))
                
                # Check for captcha or 403
                page_text = page.locator("body").inner_text().lower()
                if "captcha" in page_text or "forbidden" in page_text or "access denied" in page_text:
                    logger.warning(f"Playwright blocked by Yelp (Captcha/403) for {biz_url}.")
                    hotel.extraction_notes += " | Playwright blocked by Yelp."
                    browser.close()
                    return []
                    
                # Parse HTML with BeautifulSoup for easier DOM traversal
                html = page.content()
                soup = BeautifulSoup(html, "html.parser")
                
                review_elements = soup.find_all("li")
                for el in review_elements:
                    text_el = el.find("p", class_=lambda c: c and c.startswith("comment"))
                    if not text_el:
                        text_els = el.find_all("span", lang="en")
                        if not text_els:
                            continue
                        text_el = text_els[0]
                        
                    body_text = text_el.get_text(strip=True)
                    if len(body_text) < 20:
                        continue 
                        
                    date_str = "unknown"
                    date_span = el.find("span", string=lambda t: t and ("202" in t or "201" in t))
                    if date_span:
                        date_str = date_span.get_text(strip=True)
                        
                    rating = "unknown"
                    rating_div = el.find("div", {"role": "img"})
                    if rating_div and rating_div.get("aria-label"):
                        rating = rating_div.get("aria-label")
                        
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
                        extraction_notes="Playwright heuristic parsing"
                    )
                    reviews.append(record)
                    
                    if len(reviews) >= max_reviews:
                        break
                        
                logger.info(f"Extracted {len(reviews)} reviews from Yelp via Playwright for {hotel.hotel_name}.")
                browser.close()
                return reviews
                
        except Exception as e:
            logger.error(f"Playwright error extracting reviews for {hotel.hotel_name}: {e}")
            hotel.extraction_notes += f" | Playwright error: {str(e)}"
            return reviews
