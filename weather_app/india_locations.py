"""Comprehensive dataset of all 28 Indian States, 8 Union Territories, and their cities."""

from dataclasses import dataclass
from typing import Dict, List, Tuple

ALL_STATES_OPTION = "All States & UTs (India)"
INTERNATIONAL_OPTION = "International Cities"


@dataclass(frozen=True)
class CityEntry:
    """Represents a selectable city with its state/region and OpenWeather query string."""

    city: str
    state: str
    api_query: str

    @property
    def display_label(self) -> str:
        return f"{self.city} — {self.state}"


# All 28 States and 8 Union Territories of India with major cities & towns
INDIA_STATES_AND_CITIES: Dict[str, List[str]] = {
    "Andhra Pradesh": [
        "Visakhapatnam", "Vijayawada", "Guntur", "Tirupati", "Nellore",
        "Kurnool", "Rajahmundry", "Kakinada", "Kadapa", "Anantapur", "Amaravati",
    ],
    "Arunachal Pradesh": [
        "Itanagar", "Naharlagun", "Pasighat", "Tawang", "Ziro", "Bomdila", "Tezu",
    ],
    "Assam": [
        "Guwahati", "Silchar", "Dibrugarh", "Jorhat", "Nagaon", "Tinsukia", "Tezpur", "Bongaigaon",
    ],
    "Bihar": [
        "Patna", "Gaya", "Bhagalpur", "Muzaffarpur", "Purnia", "Darbhanga", "Bihar Sharif", "Arrah", "Begusarai",
    ],
    "Chhattisgarh": [
        "Raipur", "Bhilai", "Bilaspur", "Korba", "Durg", "Rajnandgaon", "Jagdalpur", "Ambikapur",
    ],
    "Goa": [
        "Panaji", "Margao", "Vasco da Gama", "Mapusa", "Ponda",
    ],
    "Gujarat": [
        "Ahmedabad", "Surat", "Vadodara", "Rajkot", "Bhavnagar", "Jamnagar", "Junagadh", "Gandhinagar", "Anand", "Navsari",
    ],
    "Haryana": [
        "Gurugram", "Faridabad", "Panipat", "Ambala", "Karnal", "Hisar", "Rohtak", "Sonipat", "Panchkula", "Yamunanagar",
    ],
    "Himachal Pradesh": [
        "Shimla", "Dharamshala", "Manali", "Solan", "Mandi", "Kullu", "Palampur", "Chamba", "Hamirpur",
    ],
    "Jharkhand": [
        "Ranchi", "Jamshedpur", "Dhanbad", "Bokaro", "Deoghar", "Hazaribagh", "Giridih", "Dumka",
    ],
    "Karnataka": [
        "Bengaluru", "Mysuru", "Mangaluru", "Hubballi", "Belagavi", "Kalaburagi", "Davanagere", "Ballari", "Shivamogga", "Udupi",
    ],
    "Kerala": [
        "Thiruvananthapuram", "Kochi", "Kozhikode", "Thrissur", "Kollam", "Kannur", "Alappuzha", "Palakkad", "Kottayam", "Munnar",
    ],
    "Madhya Pradesh": [
        "Bhopal", "Indore", "Jabalpur", "Gwalior", "Ujjain", "Sagar", "Rewa", "Satna", "Dewas", "Ratlam",
    ],
    "Maharashtra": [
        "Mumbai", "Pune", "Nagpur", "Nashik", "Thane", "Chhatrapati Sambhajinagar", "Solapur", "Kolhapur", "Amravati", "Navi Mumbai",
    ],
    "Manipur": [
        "Imphal", "Thoubal", "Bishnupur", "Churachandpur", "Ukhrul",
    ],
    "Meghalaya": [
        "Shillong", "Tura", "Jowai", "Nongpoh", "Cherrapunji",
    ],
    "Mizoram": [
        "Aizawl", "Lunglei", "Champhai", "Serchhip", "Kolasib",
    ],
    "Nagaland": [
        "Kohima", "Dimapur", "Mokokchung", "Tuensang", "Wokha",
    ],
    "Odisha": [
        "Bhubaneswar", "Cuttack", "Rourkela", "Puri", "Sambalpur", "Berhampur", "Balasore", "Baripada",
    ],
    "Punjab": [
        "Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda", "Mohali", "Pathankot", "Hoshiarpur", "Moga",
    ],
    "Rajasthan": [
        "Jaipur", "Jodhpur", "Udaipur", "Kota", "Bikaner", "Ajmer", "Alwar", "Bhilwara", "Sikar", "Jaisalmer",
    ],
    "Sikkim": [
        "Gangtok", "Namchi", "Gyalshing", "Mangan", "Rangpo",
    ],
    "Tamil Nadu": [
        "Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem", "Tirunelveli", "Erode", "Vellore", "Thoothukudi", "Ooty",
    ],
    "Telangana": [
        "Hyderabad", "Warangal", "Nizamabad", "Karimnagar", "Khammam", "Ramagundam", "Mahbubnagar",
    ],
    "Tripura": [
        "Agartala", "Udaipur", "Dharmanagar", "Kailashahar", "Ambassa",
    ],
    "Uttar Pradesh": [
        "Lucknow", "Kanpur", "Varanasi", "Agra", "Prayagraj", "Noida", "Ghaziabad", "Meerut", "Bareilly", "Gorakhpur", "Aligarh", "Jhansi", "Mathura",
    ],
    "Uttarakhand": [
        "Dehradun", "Haridwar", "Rishikesh", "Haldwani", "Nainital", "Roorkee", "Rudrapur", "Almora", "Mussoorie",
    ],
    "West Bengal": [
        "Kolkata", "Howrah", "Siliguri", "Durgapur", "Asansol", "Darjeeling", "Kharagpur", "Bardhaman", "Malda",
    ],
    # Union Territories
    "Andaman and Nicobar Islands": [
        "Port Blair", "Diglipur", "Mayabunder",
    ],
    "Chandigarh": [
        "Chandigarh",
    ],
    "Dadra and Nagar Haveli and Daman and Diu": [
        "Daman", "Diu", "Silvassa",
    ],
    "Delhi (NCT)": [
        "New Delhi", "Delhi", "Dwarka", "Rohini",
    ],
    "Jammu and Kashmir": [
        "Srinagar", "Jammu", "Anantnag", "Baramulla", "Udhampur", "Katra",
    ],
    "Ladakh": [
        "Leh", "Kargil",
    ],
    "Lakshadweep": [
        "Kavaratti", "Agatti", "Minicoy",
    ],
    "Puducherry": [
        "Puducherry", "Karaikal", "Mahe", "Yanam",
    ],
}

# Mapping for city names where OpenWeatherMap prefers an alternate spelling
OPENWEATHER_CITY_ALIASES: Dict[str, str] = {
    "Chhatrapati Sambhajinagar": "Aurangabad,IN",
    "Prayagraj": "Allahabad,IN",
    "Bengaluru": "Bengaluru,IN",
    "Mysuru": "Mysore,IN",
    "Mangaluru": "Mangalore,IN",
    "Hubballi": "Hubli,IN",
    "Belagavi": "Belgaum,IN",
    "Kalaburagi": "Gulbarga,IN",
    "Shivamogga": "Shimoga,IN",
    "Ballari": "Bellary,IN",
    "Gurugram": "Gurgaon,IN",
    "Ooty": "Udhagamandalam,IN",
    "Cherrapunji": "Sohra,IN",
    "Vasco da Gama": "Vasco da Gama,IN",
    "Kavaratti": "Kavaratti,IN",
}

INTERNATIONAL_CITIES: List[Tuple[str, str]] = [
    ("London", "United Kingdom"),
    ("New York", "United States"),
    ("Tokyo", "Japan"),
    ("Paris", "France"),
    ("Dubai", "UAE"),
    ("Singapore", "Singapore"),
    ("Sydney", "Australia"),
    ("Toronto", "Canada"),
    ("Berlin", "Germany"),
    ("Bangkok", "Thailand"),
    ("Kathmandu", "Nepal"),
    ("Colombo", "Sri Lanka"),
    ("Dhaka", "Bangladesh"),
]

INTERNATIONAL_COUNTRY_CODES: Dict[str, str] = {
    "United Kingdom": "GB",
    "United States": "US",
    "Japan": "JP",
    "France": "FR",
    "UAE": "AE",
    "Singapore": "SG",
    "Australia": "AU",
    "Canada": "CA",
    "Germany": "DE",
    "Thailand": "TH",
    "Nepal": "NP",
    "Sri Lanka": "LK",
    "Bangladesh": "BD",
}


def get_all_states() -> List[str]:
    """Return dropdown options for states: All States + 28 States & 8 UTs + International."""
    return [ALL_STATES_OPTION, *sorted(INDIA_STATES_AND_CITIES.keys()), INTERNATIONAL_OPTION]


def get_cities_for_state(state: str) -> List[CityEntry]:
    """Return CityEntry items for the chosen state, all India, or international."""
    if state == INTERNATIONAL_OPTION:
        entries: List[CityEntry] = []
        for city, country in INTERNATIONAL_CITIES:
            cc = INTERNATIONAL_COUNTRY_CODES.get(country, "")
            query = f"{city},{cc}" if cc else city
            entries.append(CityEntry(city=city, state=country, api_query=query))
        return entries

    if state in INDIA_STATES_AND_CITIES:
        return [
            CityEntry(
                city=city,
                state=state,
                api_query=OPENWEATHER_CITY_ALIASES.get(city, f"{city},IN"),
            )
            for city in INDIA_STATES_AND_CITIES[state]
        ]

    # Default: All Indian States & UTs
    all_entries: List[CityEntry] = []
    for st_name in sorted(INDIA_STATES_AND_CITIES.keys()):
        for city in INDIA_STATES_AND_CITIES[st_name]:
            all_entries.append(
                CityEntry(
                    city=city,
                    state=st_name,
                    api_query=OPENWEATHER_CITY_ALIASES.get(city, f"{city},IN"),
                )
            )
    return all_entries


def resolve_city_query(raw_input: str) -> str:
    """Convert a display label like 'Jaipur — Rajasthan' into an OpenWeather query."""
    text = raw_input.strip()
    if not text:
        return ""
    if "—" in text:
        city_part, region_part = [p.strip() for p in text.split("—", 1)]
        if region_part in INTERNATIONAL_COUNTRY_CODES:
            return f"{city_part},{INTERNATIONAL_COUNTRY_CODES[region_part]}"
        return OPENWEATHER_CITY_ALIASES.get(city_part, f"{city_part},IN")
    return OPENWEATHER_CITY_ALIASES.get(text, text)
