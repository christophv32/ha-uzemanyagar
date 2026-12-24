"""Constants for the Üzemanyagár integration."""
from datetime import timedelta

DOMAIN = "uzemanyagar"
VERSION = "0.2.0"

CONF_CARS = "cars"
CONF_COUNTRIES = "countries"
CONF_FUEL = "fuel"
CONF_TANK = "tank"
DEFAULT_TANK = 50
UPDATE_INTERVAL = timedelta(hours=6)

EVENT_CHANGE = f"{DOMAIN}_valtozas"
CARD_URL = f"/{DOMAIN}/uzemanyagar-card.js"
ATTRIBUTION = "Forrás: Európai Bizottság, Weekly Oil Bulletin (CC BY 4.0); EKB; NAV"

FUELS = {"benzin": "95-ös benzin", "gazolaj": "Gázolaj", "lpg": "LPG"}
