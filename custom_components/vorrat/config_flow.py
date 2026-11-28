"""Config flow for the Vorrat integration."""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout

from homeassistant import config_entries
from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_TOKEN, DOMAIN


def _validate_url(value: str) -> str:
    """Require a plain HTTPS server origin."""
    url = urlparse(value.strip())
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("invalid_url")
    host = f"[{url.hostname}]" if ":" in url.hostname else url.hostname
    return f"https://{host}{f':{url.port}' if url.port else ''}"


async def _validate_input(hass: HomeAssistant, url: str, token: str) -> None:
    """Confirm that credentials can read the pantry endpoint."""
    session = async_get_clientsession(hass)
    async with session.get(
        f"{url}/api/pantry",
        headers={"Authorization": f"Bearer {token}"},
        timeout=ClientTimeout(total=15),
    ) as response:
        if response.status == 401:
            raise InvalidAuth
        response.raise_for_status()
        data = await response.json()
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise CannotConnect


class InvalidAuth(Exception):
    """The API token was rejected."""


class CannotConnect(Exception):
    """The server could not be reached or returned invalid data."""


class VorratConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Vorrat."""

    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None):
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                url = _validate_url(user_input[CONF_URL])
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                await _validate_input(self.hass, url, user_input[CONF_TOKEN].strip())
            except ValueError:
                errors["base"] = "invalid_url"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except (CannotConnect, ClientError, asyncio.TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title="Vorrat Speisekammer",
                    data={CONF_URL: url, CONF_TOKEN: user_input[CONF_TOKEN].strip()},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default="https://"): str,
                vol.Required(CONF_TOKEN): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
