"""Coordinator for fetching pantry data from the Vorrat server."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class VorratCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the authenticated Vorrat API."""

    def __init__(self, hass: HomeAssistant, session: ClientSession, url: str, token: str) -> None:
        self.session = session
        self.url = url.rstrip("/")
        self.token = token
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Vorrat",
            update_interval=SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch pantry contents."""
        try:
            async with self.session.get(
                f"{self.url}/api/pantry",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=ClientTimeout(total=15),
            ) as response:
                if response.status == 401:
                    raise UpdateFailed("Zugriffsschlüssel abgelehnt. Vorrat-Konfiguration prüfen.")
                response.raise_for_status()
                payload = await response.json()
        except (ClientError, asyncio.TimeoutError, ValueError) as err:
            raise UpdateFailed(f"Vorrat-Server nicht erreichbar: {err}") from err

        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise UpdateFailed("Vorrat-Server lieferte eine ungültige Antwort.")

        normalized = []
        for item in items:
            if not isinstance(item, dict) or not str(item.get("name", "")).strip():
                continue
            quantity = item.get("qty", item.get("quantity", 1))
            try:
                quantity = max(1, int(quantity))
            except (TypeError, ValueError):
                quantity = 1
            normalized.append(
                {
                    "name": str(item["name"])[:120],
                    "category": str(item.get("category", "Sonstiges"))[:60],
                    "barcode": str(item.get("barcode", ""))[:32],
                    "quantity": quantity,
                }
            )
        return {"items": normalized}
