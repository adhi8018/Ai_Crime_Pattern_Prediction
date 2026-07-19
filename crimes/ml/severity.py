"""
Severity weight (1 = least severe, 10 = most severe) per crime description.

This is a rule-based judgment call — feel free to tune these numbers,
they directly shape the risk score. Anything not in this dict falls
back to DEFAULT_SEVERITY.
"""

SEVERITY_WEIGHTS = {
    "HOMICIDE": 10,
    "SEXUAL ASSAULT": 9,
    "KIDNAPPING": 9,
    "ARSON": 8,
    "FIREARM OFFENSE": 8,
    "EXTORTION": 7,
    "ROBBERY": 7,
    "DOMESTIC VIOLENCE": 7,
    "ASSAULT": 6,
    "DRUG OFFENSE": 6,
    "ILLEGAL POSSESSION": 5,
    "BURGLARY": 5,
    "CYBERCRIME": 4,
    "IDENTITY THEFT": 4,
    "FRAUD": 4,
    "VEHICLE - STOLEN": 4,
    "COUNTERFEITING": 3,
    "VANDALISM": 3,
    "PUBLIC INTOXICATION": 2,
    "TRAFFIC VIOLATION": 2,
    "SHOPLIFTING": 2,
}

DEFAULT_SEVERITY = 5


def get_severity(crime_description: str) -> int:
    return SEVERITY_WEIGHTS.get((crime_description or "").upper().strip(), DEFAULT_SEVERITY)
