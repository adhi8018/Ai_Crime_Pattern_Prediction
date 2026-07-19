"""
Static lat/long lookup for the cities present in this dataset.
The source CSV has no coordinates, so we attach them here once.
If you add new cities later, just add an entry to this dict.
"""

CITY_COORDS = {
    "Ahmedabad": (23.0225, 72.5714),
    "Chennai": (13.0827, 80.2707),
    "Ludhiana": (30.9010, 75.8573),
    "Pune": (18.5204, 73.8567),
    "Delhi": (28.7041, 77.1025),
    "Mumbai": (19.0760, 72.8777),
    "Surat": (21.1702, 72.8311),
    "Visakhapatnam": (17.6868, 83.2185),
    "Bangalore": (12.9716, 77.5946),
    "Kolkata": (22.5726, 88.3639),
    "Ghaziabad": (28.6692, 77.4538),
    "Hyderabad": (17.3850, 78.4867),
    "Jaipur": (26.9124, 75.7873),
    "Lucknow": (26.8467, 80.9462),
    "Bhopal": (23.2599, 77.4126),
    "Patna": (25.5941, 85.1376),
    "Kanpur": (26.4499, 80.3319),
    "Varanasi": (25.3176, 82.9739),
    "Nagpur": (21.1458, 79.0882),
    "Meerut": (28.9845, 77.7064),
    "Thane": (19.2183, 72.9781),
    "Indore": (22.7196, 75.8577),
    "Rajkot": (22.3039, 70.8022),
    "Vasai": (19.4259, 72.8225),
    "Agra": (27.1767, 78.0081),
    "Kalyan": (19.2403, 73.1305),
    "Nashik": (19.9975, 73.7898),
    "Srinagar": (34.0837, 74.7973),
    "Faridabad": (28.4089, 77.3178),
}
