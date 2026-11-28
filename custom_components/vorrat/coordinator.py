"""Coordinator for fetching pantry data from the Vorrat server."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class VorratCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the authenticated Vorrat API."""

    def __init__(self, hass: HomeAssistant, session: ClientSession, url: str, token: str, entry_id: str) -> None:
        self.session = session
        self.url = url.rstrip("/")
        self.token = token
        self._auto_store = Store(hass, 1, f"{DOMAIN}.{entry_id}.auto_shopping")
        self._auto_added: dict[str, str] | None = None
        self._remove_shopping_listener = hass.bus.async_listen("shopping_list_updated", self._handle_shopping_event)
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
                    "minimum_quantity": max(0, min(99, int(item.get("minimumQuantity", 0) or 0))),
                    "auto_add_to_shopping_list": item.get("autoAddToShoppingList") is True,
                    "expires_at": item.get("expiresAt"),
                    "id": str(item.get("id", item.get("barcode") or item["name"])),
                }
            )
        await self._sync_low_stock(normalized)
        return {"items": normalized}

    async def _sync_low_stock(self, items: list[dict[str, Any]]) -> None:
        """Add opted-in low-stock products once until their HA list item is completed."""
        if self._auto_added is None:
            self._auto_added = await self._auto_store.async_load() or {}
        present = {item["id"] for item in items}
        dirty = False
        for item in items:
            key = item["id"]
            low = item["auto_add_to_shopping_list"] and item["minimum_quantity"] > 0 and item["quantity"] <= item["minimum_quantity"]
            if not low or key in self._auto_added:
                continue
            if not self.hass.services.has_service("shopping_list", "add_item"):
                _LOGGER.debug("Home Assistant Shopping List is not set up; cannot add %s", item["name"])
                continue
            try:
                await self.hass.services.async_call(
                    "shopping_list", "add_item", {"name": item["name"]}, blocking=True
                )
            except Exception:  # Keep polling healthy if the shopping list service fails.
                _LOGGER.exception("Could not add %s to the Home Assistant shopping list", item["name"])
                continue
            self._auto_added[key] = item["name"]
            dirty = True
        for key in tuple(self._auto_added):
            if key not in present:
                self._auto_added.pop(key, None)
                dirty = True
        if dirty:
            await self._auto_store.async_save(self._auto_added)

    def _handle_shopping_event(self, event) -> None:
        """Allow an item to be added again after the HA shopping item is completed."""
        data = event.data
        if data.get("action") not in {"complete", "remove"}:
            return
        name = (data.get("item") or {}).get("name")
        if not name or self._auto_added is None:
            return
        removed = [key for key, product_name in self._auto_added.items() if product_name == name]
        if not removed:
            return
        for key in removed:
            self._auto_added.pop(key, None)
        self.hass.async_create_task(self._auto_store.async_save(self._auto_added))

    async def async_close(self) -> None:
        """Remove the event listener when the config entry unloads."""
        self._remove_shopping_listener()
