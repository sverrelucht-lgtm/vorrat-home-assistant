"""Constants for the Vorrat integration."""

from datetime import timedelta

DOMAIN = "vorrat"
PLATFORMS = ("sensor",)
SCAN_INTERVAL = timedelta(minutes=5)
CONF_URL = "url"
CONF_TOKEN = "token"
ATTR_ITEMS = "items"
ATTR_TOTAL_QUANTITY = "total_quantity"
