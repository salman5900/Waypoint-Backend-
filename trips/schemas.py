from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class HeroGalleryItem(BaseModel):
    url: str = Field(..., description="High-resolution landscape photo URL (>= 1200px wide, no watermarks)")
    label: str = Field(..., description="Short place label, e.g. Kerala, India or Taipei, Taiwan")
    title: str = Field(..., description="Descriptive title of the landmark or scene")
    type: Literal["origin", "destination"] = Field(..., description="Whether this photo represents the origin or destination")


class FlightOption(BaseModel):
    airline: str = Field(..., description="Airline name or primary operating carrier")
    route: str = Field(..., description="Full route using valid 3-letter IATA airport codes, e.g. COK → DXB → TPE")
    originCode: str = Field(default="", description="Valid 3-letter IATA departure airport code, e.g. COK")
    destinationCode: str = Field(default="", description="Valid 3-letter IATA arrival airport code, e.g. TPE")
    originCity: str = Field(default="", description="Departure airport city name, e.g. Kochi")
    destinationCity: str = Field(default="", description="Arrival airport city name, e.g. Taipei")
    estimatedPrice: float = Field(..., description="Estimated cost per traveler in the specified currency")
    duration: str = Field(..., description="Flight duration, e.g. 9h 45m")
    stops: str = Field(..., description="Number of stops, e.g. Nonstop, 1 Stop via DXB")
    bookingSearchUrl: str = Field(..., description="Direct search link on Google Flights or Skyscanner")
    tip: str = Field(..., description="Actionable booking recommendation or best day to fly")


class HotelRecommendation(BaseModel):
    name: str = Field(..., description="Hotel or property name")
    neighborhood: str = Field(..., description="Neighborhood or area location")
    pricePerNight: float = Field(..., description="Estimated nightly rate in the specified currency")
    rating: str = Field(..., description="Guest rating or star rating, e.g. 4.6/5 or 4-star")
    whyItFits: str = Field(..., description="Why this accommodation matches the traveler's style and budget")
    bookingSearchUrl: str = Field(..., description="Direct search link on Google Hotels or Booking.com")


class ActivityItem(BaseModel):
    time: str = Field(..., description="Time of day or slot, e.g. 09:00 AM or Morning")
    title: str = Field(..., description="Title of the activity or attraction")
    category: str = Field(..., description="Category: sightseeing, transit, experience, or shopping")
    description: str = Field(..., description="Concise description and insider tips")
    estimatedCost: float = Field(..., description="Estimated entry fee or ticket cost per person")
    mapOrBookingUrl: str = Field(..., description="Direct Google Maps or official ticket booking link")
    imageUrl: str = Field(default="", description="Unique high-resolution landscape photo URL matching this specific landmark or activity")
    imageAlt: str = Field(default="", description="Descriptive alt text for the activity photo")
    lat: Optional[float] = Field(default=None, description="Latitude of the activity in decimal degrees within the destination metro area")
    lng: Optional[float] = Field(default=None, description="Longitude of the activity in decimal degrees within the destination metro area")
    address: str = Field(default="", description="Street address or neighborhood location")
    distanceFromPrevKm: Optional[float] = Field(default=None, description="Estimated travel distance from previous stop in kilometers")
    durationFromPrevMin: Optional[int] = Field(default=None, description="Estimated travel duration from previous stop in minutes")
    travelModeFromPrev: Optional[str] = Field(default=None, description="Travel mode from previous stop: walking, transit, or driving")


class RestaurantPick(BaseModel):
    name: str = Field(..., description="Restaurant, cafe, or eatery name")
    cuisine: str = Field(..., description="Cuisine type or culinary style")
    priceRange: str = Field(..., description="Price level indicator, e.g. $, $$, $$$")
    signatureDish: str = Field(..., description="Must-try local dish or specialty")
    rating: Optional[float] = Field(default=None, description="Guest rating out of 5, e.g. 4.6")
    mapUrl: str = Field(..., description="Google Maps search link for easy navigation")
    imageUrl: str = Field(default="", description="Unique high-resolution photo URL matching the restaurant's cuisine, signature dish, or dining ambiance")
    imageAlt: str = Field(default="", description="Descriptive alt text for the restaurant photo")
    lat: Optional[float] = Field(default=None, description="Latitude of the restaurant in decimal degrees within the destination metro area")
    lng: Optional[float] = Field(default=None, description="Longitude of the restaurant in decimal degrees within the destination metro area")


class DayPlan(BaseModel):
    day: int = Field(..., description="Day number (1, 2, 3...)")
    theme: str = Field(..., description="Theme or focus of the day, e.g. Historic Heart & Shrines")
    totalDistanceKm: float = Field(default=0.0, description="Total estimated travel distance across the day's stops in kilometers")
    estimatedTravelMinutes: int = Field(default=0, description="Total estimated transit/travel time across the day's stops in minutes")
    activities: List[ActivityItem] = Field(
        default_factory=list,
        description="Full-day ordered schedule of 4-5 distinct activities/places covering morning, midday, afternoon, and evening"
    )
    restaurantPicks: List[RestaurantPick] = Field(
        default_factory=list,
        description="Recommended dining options covering all daily meals (at least 3 distinct spots per day: breakfast/cafe, lunch, and dinner)"
    )


class BudgetBreakdown(BaseModel):
    flights: float = Field(..., description="Estimated total cost for flights")
    accommodation: float = Field(..., description="Estimated total cost for lodging")
    foodAndDining: float = Field(..., description="Estimated total cost for meals and drinks")
    activitiesAndLocalTransit: float = Field(..., description="Estimated total cost for activities and local transit")
    totalEstimated: float = Field(..., description="Overall sum of all estimated expenses")
    currency: str = Field(..., description="Currency code, e.g. USD, EUR, INR")


class TripItinerarySchema(BaseModel):
    tripTitle: str = Field(..., description="Catchy descriptive title for the journey")
    summary: str = Field(..., description="High-level overview of the travel itinerary")
    heroImage: str = Field(default="", description="Primary high-resolution landscape destination photo URL (backward compatibility)")
    heroImages: List[str] = Field(
        default_factory=list,
        description="3 to 5 distinct, high-resolution landscape photo URLs matching the destination city and iconic landmarks (never repeat identical URLs)"
    )
    heroGallery: List[HeroGalleryItem] = Field(
        default_factory=list,
        description="1-2 origin photos (type='origin') followed by 1-2 destination photos (type='destination')"
    )
    budgetBreakdown: BudgetBreakdown = Field(..., description="Itemized budget allocation")
    flightOptions: List[FlightOption] = Field(default_factory=list, description="Curated flight options with valid IATA codes and direct booking links")
    hotelRecommendations: List[HotelRecommendation] = Field(default_factory=list, description="Curated hotel options with direct booking links")
    days: List[DayPlan] = Field(default_factory=list, description="Day-by-day itinerary roadmap")

    @field_validator('heroImages', mode='after')
    @classmethod
    def deduplicate_hero_images(cls, v: List[str]) -> List[str]:
        seen = set()
        deduped = []
        for url in v:
            clean_url = url.strip() if isinstance(url, str) else ""
            if clean_url and clean_url not in seen:
                seen.add(clean_url)
                deduped.append(clean_url)
        return deduped
