# Vorrat

Vorrat is a barcode-based pantry list with a small self-hosted sync API and a Home Assistant integration.

## Home Assistant integration

The custom integration adds two sensors:

- `sensor.vorrat_produkte`: number of distinct pantry entries, plus an `items` attribute.
- `sensor.vorrat_menge`: total quantity across all entries.

The integration polls the Vorrat API every five minutes. The API token is entered in Home Assistant's config flow and is sent only to the configured HTTPS server.

### Install

In Home Assistant, open **Marketplace → Browse → Add via link** and enter this repository URL. Install the **Vorrat** integration, then add it under **Settings → Devices & services → Add integration**. Enter the HTTPS Funnel URL and the API access token.

## Dashboard

`dashboard/vorrat-dashboard.yaml` contains a Lovelace view example. It shows product count, total quantity, and the current product list.

## API

`GET /api/pantry` returns `{ "items": [...] }`. `PUT /api/pantry` replaces the list. Both routes require an `Authorization: Bearer <token>` header. The health endpoint exposes no pantry data.

Product lookups use Open Food Facts. Pantry data is stored by the user's own Vorrat server.
