import hashlib
import urllib.parse

def generate_google_maps_link(hotel_name: str, address: str, lat: str, lon: str) -> str:
    """Generate a Google Maps link from available data."""
    if lat != "unknown" and lon != "unknown":
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
    
    query = f"{hotel_name} {address}".strip()
    if query:
        encoded = urllib.parse.quote(query)
        return f"https://www.google.com/maps/search/?api=1&query={encoded}"
    
    return "unknown"

def generate_id_from_string(text: str) -> str:
    """Generate a short MD5 hash ID from a string."""
    return hashlib.md5(text.encode('utf-8')).hexdigest()[:16]
