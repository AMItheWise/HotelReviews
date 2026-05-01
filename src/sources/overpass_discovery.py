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

    def _get_area_id(self, city: str, country: str) -> str:
        """Resolve OSM Area ID via Nominatim for better international support."""
        logger.info(f"Resolving area ID for {city}, {country} via Nominatim...")
        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": f"{city}, {country}",
            "format": "json",
            "limit": 5
        }
        try:
            # We use a custom UA as required by Nominatim usage policy
            headers = HEADERS.copy()
            headers["User-Agent"] = "HotelExtractionTestBot/1.0"
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            if not data:
                return None
            
            # Prefer relations, then ways, then nodes
            for osm_type in ["relation", "way", "node"]:
                for res in data:
                    if res.get("osm_type") == osm_type:
                        osm_id = int(res.get("osm_id"))
                        if osm_type == "relation":
                            return str(osm_id + 3600000000)
                        else:
                            return str(osm_id + 2400000000)
            
            # Last resort: first result
            res = data[0]
            osm_id = int(res.get("osm_id"))
            if res.get("osm_type") == "relation":
                return str(osm_id + 3600000000)
            else:
                return str(osm_id + 2400000000)
                
        except Exception as e:
            logger.warning(f"Nominatim lookup failed: {e}")
            return None

    def search_hotels(self, city: str, country: str, limit: int) -> List[HotelRecord]:
        logger.info(f"Searching for hotels in {city}, {country} via Overpass API (limit: {limit})")
        
        # Use Nominatim to get a precise Area ID. This handles international names
        # like İstanbul or München much better than simple string matching.
        area_id = self._get_area_id(city, country)
        
        if area_id:
            logger.info(f"Using resolved Area ID: {area_id}")
            query = f"""
            [out:json][timeout:60];
            area({area_id})->.searchArea;
            (
              node["tourism"="hotel"](area.searchArea);
              way["tourism"="hotel"](area.searchArea);
              relation["tourism"="hotel"](area.searchArea);
            );
            out center {limit};
            """
        else:
            logger.warning("Could not resolve Area ID, falling back to name-based search.")
            query = f"""
            [out:json][timeout:60];
            (
              area[name="{city}"];
              area["name:en"="{city}"];
            )->.searchArea;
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
