import logging
import requests
from typing import List
from tenacity import retry, wait_exponential, stop_after_attempt
from .base import HotelDiscoverySource
from ..models import HotelRecord
from ..utils import generate_google_maps_link, generate_id_from_string
from ..config import HEADERS

logger = logging.getLogger(__name__)

class OverpassHotelDiscovery(HotelDiscoverySource):
    """
    Uses OpenStreetMap Overpass API to reliably discover hotels.
    This is public data without bot protection.
    """
    
    OVERPASS_URL = "http://overpass-api.de/api/interpreter"
    
    @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
    def _fetch_overpass_data(self, query: str) -> dict:
        response = requests.post(self.OVERPASS_URL, data={"data": query}, headers=HEADERS)
        response.raise_for_status()
        return response.json()

    def search_hotels(self, city: str, country: str, limit: int) -> List[HotelRecord]:
        logger.info(f"Searching for hotels in {city}, {country} via Overpass API (limit: {limit})")
        
        # Overpass query to find nodes/ways with tourism=hotel in the bounding area
        # We use a bounding box for NYC approximately. Alternatively we can use geocodeArea.
        # But for reliability, we use a generic geocodeArea for the city.
        query = f"""
        [out:json][timeout:25];
        area[name="{city}"]->.searchArea;
        (
          node["tourism"="hotel"](area.searchArea);
          way["tourism"="hotel"](area.searchArea);
          relation["tourism"="hotel"](area.searchArea);
        );
        out center {limit};
        """
        
        try:
            data = self._fetch_overpass_data(query)
        except Exception as e:
            logger.error(f"Failed to fetch Overpass data: {e}")
            return []
            
        elements = data.get("elements", [])
        hotels = []
        
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name")
            
            if not name:
                continue
                
            lat = str(el.get("lat", el.get("center", {}).get("lat", "unknown")))
            lon = str(el.get("lon", el.get("center", {}).get("lon", "unknown")))
            
            addr_street = tags.get("addr:street", "")
            addr_housenumber = tags.get("addr:housenumber", "")
            full_address = "unknown"
            if addr_street:
                full_address = f"{addr_housenumber} {addr_street}, {city}".strip()
                
            website = tags.get("website", "unknown")
            phone = tags.get("phone", "unknown")
            email = tags.get("email", "unknown")
            stars = tags.get("stars", "unknown")
            
            # Amenities parsing (basic)
            amenities = []
            if tags.get("internet_access") == "yes": amenities.append("Internet")
            if tags.get("wheelchair") == "yes": amenities.append("Wheelchair Accessible")
            if tags.get("swimming_pool") == "yes": amenities.append("Pool")
            amenities_str = ", ".join(amenities) if amenities else "unknown"
            
            hotel_id = generate_id_from_string(f"osm_{el.get('id')}_{name}")
            
            map_link = generate_google_maps_link(name, full_address, lat, lon)
            
            record = HotelRecord(
                hotel_id=hotel_id,
                city=city,
                country=country,
                hotel_name=name,
                star_rating=stars,
                amenities=amenities_str,
                full_address=full_address,
                hotel_email=email,
                latitude=lat,
                longitude=lon,
                hotel_source_website="OpenStreetMap",
                hotel_source_url=website if website != "unknown" else f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}",
                google_map_link=map_link,
                extraction_notes=f"OSM ID: {el.get('id')}"
            )
            hotels.append(record)
            
            if len(hotels) >= limit:
                break
                
        logger.info(f"Discovered {len(hotels)} hotels via Overpass API.")
        return hotels
