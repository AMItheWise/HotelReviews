from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class HotelRecord(BaseModel):
    hotel_id: str
    city: str
    country: str
    hotel_name: str
    star_rating: str = "unknown"
    amenities: str = "unknown"
    hotel_photo_links: str = "unknown"
    full_address: str = "unknown"
    location_area: str = "unknown"
    google_map_link: str = "unknown"
    pet_friendly: str = "unknown"
    hotel_email: str = "unknown"
    latitude: str = "unknown"
    longitude: str = "unknown"
    total_review_count: str = "unknown"
    hotel_source_website: str = "unknown"
    hotel_source_url: str = "unknown"
    scraped_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    extraction_notes: str = ""

class ReviewRecord(BaseModel):
    review_id: str
    hotel_id: str
    hotel_name: str
    city: str
    reviewer_name: str = "unknown"
    review_date: str = "unknown"
    review_score_raw: str = "unknown"
    review_score_type: str = "unknown"
    review_score_normalized_0_10: str = "unknown"
    review_title: str = "unknown"
    review_body: str = "unknown"
    full_text_comment: str = "unknown"
    source_website: str = "unknown"
    source_url: str = "unknown"
    scraped_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    extraction_notes: str = ""
