from abc import ABC, abstractmethod
from typing import List
from ..models import HotelRecord, ReviewRecord

class HotelDiscoverySource(ABC):
    @abstractmethod
    def search_hotels(self, city: str, country: str, limit: int) -> List[HotelRecord]:
        """
        Search for hotels in a given city.
        Should return a list of HotelRecord objects up to `limit`.
        """
        pass

class ReviewSource(ABC):
    @abstractmethod
    def extract_reviews(self, hotel: HotelRecord, max_reviews: int) -> List[ReviewRecord]:
        """
        Extract reviews for a specific hotel.
        Should return a list of ReviewRecord objects up to `max_reviews`.
        """
        pass
