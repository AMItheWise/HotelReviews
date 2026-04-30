import logging
import time
import random
import re
import urllib.parse
from typing import List
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from .base import ReviewSource
from ..models import HotelRecord, ReviewRecord
from ..utils import generate_id_from_string
from ..config import USER_AGENT
from ..normalizers import normalize_score_0_10, normalize_date, clean_html

logger = logging.getLogger(__name__)

class BookingReviewSource(ReviewSource):
    """
    Uses Playwright to execute a search on Booking.com and extract ALL reviews via modal pagination.
    Also enriches the HotelRecord with missing fields like photos, ratings, and pet policy.
    """

    def extract_reviews(self, hotel: HotelRecord, max_reviews: int) -> List[ReviewRecord]:
        logger.info(f"Extracting reviews and hotel data for {hotel.hotel_name} from Booking.com...")
        
        query = f"{hotel.hotel_name} {hotel.city}".strip()
        encoded_query = urllib.parse.quote(query)
        search_url = f"https://www.booking.com/searchresults.html?ss={encoded_query}&lang=en-us"
        
        reviews = []
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 HotelExtractionTestBot/1.0"
                context = browser.new_context(user_agent=ua)
                page = context.new_page()
                
                logger.info(f"Navigating to Booking.com search...")
                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                
                try:
                    page.wait_for_selector("a[data-testid='title-link']", timeout=10000)
                except Exception:
                    pass
                
                page_html = page.content().lower()
                if "px-captcha" in page_html or "datadome" in page_html:
                    logger.warning(f"Booking.com blocked access with Captcha for {hotel.hotel_name}.")
                    hotel.extraction_notes += " | Booking.com Captcha."
                    browser.close()
                    return []
                
                links = page.locator("a[data-testid='title-link']").all()
                biz_url = None
                if links:
                    href = links[0].get_attribute("href")
                    if href:
                        biz_url = href.split("?")[0]
                        
                if not biz_url:
                    logger.warning(f"Could not find a Booking.com page for {hotel.hotel_name}.")
                    hotel.extraction_notes += " | Booking.com page not found."
                    browser.close()
                    return []
                    
                logger.info(f"Found Booking.com URL, navigating...")
                page.goto(biz_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(random.uniform(3, 5))
                
                # --- EXTRACT HOTEL ENRICHMENT DATA ---
                html = page.content()
                soup = BeautifulSoup(html, "html.parser")
                
                # Star rating — the quality-rating button has aria-label like "4 out of 5 stars"
                quality_btn = soup.find(attrs={"data-testid": "quality-rating"})
                if quality_btn:
                    aria = quality_btn.get("aria-label", "")
                    star_match = re.search(r'(\d+)\s*out of\s*\d+\s*stars?', aria, re.IGNORECASE)
                    if star_match:
                        hotel.star_rating = f"{star_match.group(1)} stars"
                        
                # Review count
                score_div = soup.find("div", {"data-testid": "review-score-component"})
                if score_div:
                    text = score_div.get_text(separator=" ")
                    match = re.search(r'([\d,]+)\s*reviews?', text, re.IGNORECASE)
                    if match:
                        hotel.total_review_count = match.group(1).replace(",", "")
                        
                # Photos
                images = soup.find_all("img")
                photos = []
                for img in images:
                    src = img.get("src", "")
                    if "images/hotel/max" in src and src not in photos:
                        photos.append(src)
                if photos:
                    hotel.hotel_photo_links = ", ".join(photos[:5])
                    
                # Location Area
                breadcrumbs = soup.find_all(attrs={"data-testid": "breadcrumb-item"})
                if breadcrumbs:
                    items = [clean_html(b.get_text()) for b in breadcrumbs]
                    if len(items) >= 2:
                        hotel.location_area = items[-2]
                        
                # Pet Friendly
                facilities_text = " ".join([f.get_text() for f in soup.find_all("div", {"data-testid": "facility-list"})])
                if not facilities_text:
                    facilities_text = soup.get_text()
                    
                if "Pets are allowed" in facilities_text or "Pet friendly" in facilities_text:
                    hotel.pet_friendly = "yes"
                elif "Pets are not allowed" in facilities_text:
                    hotel.pet_friendly = "no"
                
                # --- EXTRACT REVIEWS VIA MODAL PAGINATION ---
                try:
                    # Use testids found in the actual HTML dump
                    button = page.locator("[data-testid='fr-read-all-reviews']")
                    if button.count() == 0:
                        button = page.locator("[data-testid='read-all-actionable']")
                    if button.count() == 0:
                        button = page.locator("[data-testid='review-score-read-all-actionable']")
                    if button.count() == 0:
                        button = page.locator("button:has-text('Read all reviews')")
                    if button.count() == 0:
                        button = page.locator("a:has-text('Read all reviews')")
                        
                    if button.count() > 0:
                        logger.info("Opening reviews modal...")
                        button.first.click()
                        time.sleep(4)
                        
                        while len(reviews) < max_reviews:
                            modal_html = page.content()
                            modal_soup = BeautifulSoup(modal_html, "html.parser")
                            
                            # Booking review cards in modal
                            review_cards = modal_soup.find_all("div", {"data-testid": "review-card"})
                                
                            if not review_cards:
                                logger.info("No more reviews found on this page.")
                                break
                                
                            logger.info(f"Parsing {len(review_cards)} reviews from current page...")
                            for card in review_cards:
                                if len(reviews) >= max_reviews:
                                    break
                                    
                                # Review Title
                                title = "unknown"
                                title_elem = card.find(attrs={"data-testid": "review-title"})
                                if title_elem:
                                    title = clean_html(title_elem.get_text())
                                    
                                # Review Body
                                pos_elem = card.find(attrs={"data-testid": "review-positive-text"})
                                neg_elem = card.find(attrs={"data-testid": "review-negative-text"})
                                body = ""
                                if pos_elem: body += clean_html(pos_elem.get_text()) + " "
                                if neg_elem: body += clean_html(neg_elem.get_text())
                                body = body.strip()
                                
                                if not body:
                                    # Fallback
                                    body_elem = card.find(attrs={"data-testid": "review-text"})
                                    if body_elem: body = clean_html(body_elem.get_text())
                                    
                                if not body:
                                    continue
                                    
                                # Reviewer Name — inside review-avatar div, text is like "R Reddy2travel United States"
                                # The first span is the single-letter avatar, so we grab all text nodes > 1 char
                                reviewer = "unknown"
                                avatar_div = card.find(attrs={"data-testid": "review-avatar"})
                                if avatar_div:
                                    texts = [t for t in avatar_div.stripped_strings if len(t) > 1]
                                    if texts:
                                        reviewer = clean_html(texts[0])
                                    
                                # Review Date
                                date_str = "unknown"
                                date_elem = card.find(attrs={"data-testid": "review-date"})
                                if date_elem:
                                    raw_date = clean_html(date_elem.get_text())
                                    date_str = normalize_date(raw_date.replace("Reviewed: ", "").strip())
                                    
                                # Review Score
                                score = "unknown"
                                score_elem = card.find(attrs={"data-testid": "review-score"})
                                if score_elem:
                                    # Text might be "Scored 10 10", we extract the digit
                                    score_text = clean_html(score_elem.get_text())
                                    match = re.search(r'([\d\.]+)', score_text)
                                    if match:
                                        score = match.group(1)
                                    
                                rev_id = generate_id_from_string(f"booking_{hotel.hotel_id}_{reviewer}_{body[:20]}")
                                
                                record = ReviewRecord(
                                    review_id=rev_id,
                                    hotel_id=hotel.hotel_id,
                                    hotel_name=hotel.hotel_name,
                                    city=hotel.city,
                                    reviewer_name=reviewer,
                                    review_date=date_str,
                                    review_score_raw=score,
                                    review_score_type="out of 10",
                                    review_score_normalized_0_10=normalize_score_0_10(f"{score} out of 10") if score != "unknown" else "unknown",
                                    review_title=title,
                                    review_body=body[:100] + "..." if len(body) > 100 else body,
                                    full_text_comment=body,
                                    source_website="Booking.com",
                                    source_url=biz_url,
                                    extraction_notes=""
                                )
                                reviews.append(record)
                                
                            # Check for next page
                            next_button = page.locator("button[aria-label='Next page']")
                            if next_button.count() == 0:
                                # Sometimes it's an 'a' tag or generic button
                                next_button = page.locator(".bui-pagination__item--next, .c-pagination__next")
                            
                            if next_button.count() > 0 and not next_button.first.is_disabled():
                                logger.info("Clicking next page in reviews modal...")
                                try:
                                    next_button.first.click()
                                    time.sleep(random.uniform(3, 5))
                                except Exception as e:
                                    logger.warning(f"Could not click next page: {e}")
                                    break
                            else:
                                break
                    else:
                        logger.warning(f"Could not find 'Read all reviews' button for {hotel.hotel_name}")
                        hotel.extraction_notes += " | Reviews modal not found"
                except Exception as e:
                    logger.error(f"Error paginating reviews for {hotel.hotel_name}: {e}")
                    hotel.extraction_notes += " | Modal pagination error"

                logger.info(f"Extracted {len(reviews)} reviews from Booking.com for {hotel.hotel_name}.")
                browser.close()
                return reviews
                
        except Exception as e:
            logger.error(f"Playwright error extracting reviews for {hotel.hotel_name}: {e}")
            hotel.extraction_notes += f" | Booking.com error: {str(e)}"
            return reviews
