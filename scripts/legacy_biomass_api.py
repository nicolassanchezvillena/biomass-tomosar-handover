import os
from getpass import getpass
import json
import time
from pathlib import Path
from urllib.parse import urlparse

import requests


CATALOGUE = "https://catalog.maap.eo.esa.int/catalogue"
COLLECTION_ID = "BiomassLevel1cIOC"
OUTPUT_JSON = Path("maap_biomass_l1c_ioc_products.json")
REQUEST_TIMEOUT = 120
MAX_SEARCH_ATTEMPTS = 3

CLIENT_ID = "offline-token"
TOKEN_URL = (
    "https://iam.maap.eo.esa.int/"
    "realms/esa-maap/"
    "protocol/openid-connect/token"
)


def raise_for_status_with_body(response: requests.Response) -> None:
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        body = response.text[:1000]
        raise requests.HTTPError(f"{exc}\nResponse body:\n{body}") from exc


def get_access_token(offline_token: str) -> str:
    data = {
        "client_id": CLIENT_ID,
        "client_secret": os.environ["MAAP_CLIENT_SECRET"],
        "grant_type": "refresh_token",
        "refresh_token": offline_token,
        "scope": "offline_access openid",
    }

    response = requests.post(TOKEN_URL, data=data, timeout=REQUEST_TIMEOUT)
    print("Token HTTP:", response.status_code)
    raise_for_status_with_body(response)
    return response.json()["access_token"]


def load_cached_search_results() -> list[dict]:
    if not OUTPUT_JSON.exists():
        return []

    print(f"Using cached search JSON: {OUTPUT_JSON.resolve()}")
    data = json.loads(OUTPUT_JSON.read_text(encoding="utf-8"))
    return data.get("features", [])


def search_biomass_by_stack_id(
    stack_id: str,
    limit: int = 10,
    use_cache_on_timeout: bool = True,
) -> list[dict]:
    params = {
        "collections": COLLECTION_ID,
        "limit": limit,
        "filter-lang": "cql2-text",
        "filter": f"\"eofeos:stack_id\" = '{stack_id}'",
    }
    headers = {
        "Accept": "application/geo+json",
        "User-Agent": "Mozilla/5.0",
    }

    last_error = None
    for attempt in range(1, MAX_SEARCH_ATTEMPTS + 1):
        try:
            print(f"Search attempt {attempt}/{MAX_SEARCH_ATTEMPTS} ...")
            response = requests.get(
                f"{CATALOGUE}/search",
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            print("Search HTTP:", response.status_code)
            raise_for_status_with_body(response)

            data = response.json()
            OUTPUT_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(f"Saved search JSON to {OUTPUT_JSON.resolve()}")

            return data.get("features", [])
        except requests.exceptions.Timeout as exc:
            last_error = exc
            print(f"Search timed out after {REQUEST_TIMEOUT} seconds.")
        except requests.exceptions.RequestException as exc:
            last_error = exc
            print(f"Search request failed: {exc}")

        if attempt < MAX_SEARCH_ATTEMPTS:
            wait_seconds = 5 * attempt
            print(f"Retrying in {wait_seconds} seconds...")
            time.sleep(wait_seconds)

    if use_cache_on_timeout:
        cached_features = load_cached_search_results()
        if cached_features:
            print("MAAP search failed, but cached results were loaded successfully.")
            return cached_features

    raise RuntimeError(f"MAAP search failed and no cached results were available: {last_error}")


def get_product_level(feature: dict) -> str:
    product_id = feature.get("id", "")
    if "__1S_" in product_id:
        return "1S"
    if "__1M_" in product_id:
        return "1M"
    return ""


def filter_science_products(features: list[dict]) -> list[dict]:
    return [feature for feature in features if get_product_level(feature) == "1S"]


def print_products(features: list[dict]) -> None:
    print(f"\n{len(features)} products found")
    for idx, feature in enumerate(features, 1):
        properties = feature.get("properties", {})
        assets = feature.get("assets", {})
        product_level = get_product_level(feature)
        datetime_value = properties.get("datetime", "")

        print(f"\n{idx:02d}. {feature.get('id')}")
        print(f"    product_level: {product_level}")
        print(f"    datetime: {datetime_value}")
        print(f"    assets: {', '.join(assets.keys())}")

        product_asset = assets.get("product")
        if product_asset:
            print(f"    product file: {product_asset.get('file:local_path', '')}")


def choose_download_assets(feature: dict, asset_keys: list[str] | None = None) -> dict:
    assets = feature.get("assets", {})
    if asset_keys:
        return {key: assets[key] for key in asset_keys if key in assets}
    if "product" in assets:
        return {"product": assets["product"]}
    return {
        key: asset
        for key, asset in assets.items()
        if asset.get("href") and "data" in asset.get("roles", [])
    }


def download_feature_assets(
    feature: dict,
    access_token: str,
    download_dir: Path,
    asset_keys: list[str] | None = None,
) -> list[Path]:
    download_dir.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {access_token}"}
    downloaded_paths = []

    selected_assets = choose_download_assets(feature, asset_keys)
    if not selected_assets:
        print("No downloadable assets found for selected feature.")
        return downloaded_paths

    for asset_key, asset in selected_assets.items():
        href = asset.get("href")
        if not href:
            continue

        filename = asset.get("file:local_path") or Path(urlparse(href).path).name
        outpath = download_dir / Path(filename).name

        print(f"\nDownloading asset: {asset_key}")
        print(href)
        response = requests.get(href, headers=headers, stream=True, timeout=REQUEST_TIMEOUT)
        print("Download HTTP:", response.status_code)
        raise_for_status_with_body(response)

        with open(outpath, "wb") as dst:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    dst.write(chunk)

        print(f"Saved: {outpath}")
        downloaded_paths.append(outpath)

    return downloaded_paths


# ==========================================
# Execution Example
# ==========================================
if __name__ == "__main__":
    stack_id = "BIO_S1_STA__ID_20250605T231802_20250620T231823_C_G___M___N0035_W0764_D_01_DGLGT5"
    limit = 20  # should be 7 ?
    KEEP_ONLY_1S_PRODUCTS = True
    USE_CACHE_ON_TIMEOUT = True

    DOWNLOAD_SELECTED_PRODUCT = False
    SELECTED_PRODUCT_INDEX = 0
    DOWNLOAD_DIR = Path("selected_maap_stack_download")

    biomass_products = search_biomass_by_stack_id(
        stack_id,
        limit=limit,
        use_cache_on_timeout=USE_CACHE_ON_TIMEOUT,
    )
    if KEEP_ONLY_1S_PRODUCTS:
        biomass_products = filter_science_products(biomass_products)
    print_products(biomass_products)

    if DOWNLOAD_SELECTED_PRODUCT and biomass_products:
        access_token = get_access_token(getpass("ESA MAAP offline token: "))
        selected_feature = biomass_products[SELECTED_PRODUCT_INDEX]
        download_feature_assets(
            selected_feature,
            access_token,
            DOWNLOAD_DIR,
            asset_keys=None,
        )
