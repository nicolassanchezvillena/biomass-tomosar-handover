#!/usr/bin/env python3
"""BIOMASS Level-1C TomoSAR exploration from local files or ESA MAAP.

This research prototype combines the catalogue, stack inspection, geometry,
beamforming and Capon steps from the original notebooks for one image location.
It is not an operational canopy-height product. See README for limitations.

Remote streaming reads image windows if the MAAP server/GDAL support it, but
downloads each NetCDF LUT to a local cache. Set a temporary access token in
MAAP_ACCESS_TOKEN; credentials are not accepted as command-line arguments.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urljoin, urlsplit

import numpy as np

CATALOG = 'https://catalog.maap.eo.esa.int/catalogue/search'
ASSET_HOST = 'catalog.maap.eo.esa.int'
MANIFEST_FIELDS = (
    'product_id', 'datetime', 'stack_id', 'repeat_cycle_id',
    'is_coregistration_primary', 'orbit_state', 'instrument_mode',
    'i_abs_href', 'i_phase_href', 'lut_nc_href',
)
ASSETS = {
    'amplitude': ('i_abs_href', 'i_abs_path', 'i_abs_tiff', 'i_abs.tiff'),
    'phase': ('i_phase_href', 'i_phase_path', 'i_phase_tiff', 'i_phase.tiff'),
    'lut': ('lut_nc_href', 'lut_nc_path', 'lut_nc', 'lut.nc'),
}
PRODUCT_ID = re.compile(r'^[A-Za-z0-9_-]+$')


class PipelineError(Exception):
    """An actionable input, access or data-quality problem."""


def dependency(name: str):
    try:
        return __import__(name)
    except ImportError as exc:
        raise PipelineError(f'Missing {name}. Install the dependencies in environment.yml.') from exc


def public_url(value: str, *, host: str | None = None, query_ok: bool = False) -> str:
    """Accept only HTTPS and avoid persisting signed URLs or credentials."""
    parts = urlsplit(value)
    if parts.scheme.lower() != 'https' or not parts.hostname or parts.username or parts.password:
        raise PipelineError('Remote URLs must be HTTPS and must not contain credentials.')
    if host and parts.hostname.lower() != host.lower():
        raise PipelineError(f'Remote host is not the configured trusted host ({host}).')
    if not query_ok and (parts.query or parts.fragment):
        raise PipelineError('An asset URL contains a query or fragment; do not save signed URLs in manifests.')
    return value


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use dates in YYYY-MM-DD format.') from exc


def asset_from_stac(assets: dict, preferred: str, suffix: str) -> str:
    exact = assets.get(preferred, {})
    if isinstance(exact, dict) and exact.get('href'):
        href = str(exact['href'])
        if urlsplit(href).path.lower().endswith(suffix):
            return public_url(href, host=ASSET_HOST)
    matches = []
    for asset in assets.values():
        if not isinstance(asset, dict):
            continue
        href = asset.get('href')
        if href and urlsplit(str(href)).path.lower().endswith(suffix):
            matches.append(public_url(str(href), host=ASSET_HOST))
    if len(set(matches)) > 1:
        raise PipelineError(f'A catalogue item contains multiple {suffix} assets; inspect it manually.')
    return matches[0] if matches else ''


def stac_record(item: dict) -> dict:
    props = item.get('properties') or {}
    assets = item.get('assets') or {}
    return {
        'product_id': str(item.get('id') or ''),
        'datetime': str(props.get('datetime') or props.get('start_datetime') or ''),
        'stack_id': str(props.get('eofeos:stack_id') or ''),
        'repeat_cycle_id': str(props.get('eofeos:repeat_cycle_id') or ''),
        'is_coregistration_primary': str(props.get('eofeos:is_coregistration_primary', '')),
        'orbit_state': str(props.get('sat:orbit_state') or ''),
        'instrument_mode': str(props.get('sar:instrument_mode') or ''),
        'i_abs_href': asset_from_stac(assets, 'enclosure_i_abs_tiff', '_i_abs.tiff'),
        'i_phase_href': asset_from_stac(assets, 'enclosure_i_phase_tiff', '_i_phase.tiff'),
        'lut_nc_href': asset_from_stac(assets, 'enclosure_nc', '_lut.nc'),
    }


def search_catalogue(bbox: list[float], start: dt.date, end: dt.date,
                     page_size: int = 100, max_pages: int = 20) -> tuple[list[dict], bool]:
    if not (-180 <= bbox[0] < bbox[2] <= 180 and -90 <= bbox[1] < bbox[3] <= 90):
        raise PipelineError('Bounding box must be west south east north in longitude/latitude degrees.')
    if end < start:
        raise PipelineError('End date must be on or after start date.')
    if not (1 <= page_size <= 1000 and 1 <= max_pages <= 1000):
        raise PipelineError('Page size and maximum pages must be between 1 and 1000.')
    requests = dependency('requests')
    payload = {
        'collections': ['BiomassLevel1c'], 'bbox': bbox,
        'datetime': f'{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z',
        'limit': page_size,
    }
    url, method, body = CATALOG, 'POST', payload
    records, seen, next_link = [], set(), None
    with requests.Session() as session:
        for _ in range(max_pages):
            public_url(url, host=ASSET_HOST, query_ok=True)
            try:
                response = session.request(method, url, json=body if method == 'POST' else None,
                                           timeout=(15, 60), allow_redirects=False)
                if not 200 <= response.status_code < 300:
                    raise PipelineError(f'MAAP catalogue returned HTTP {response.status_code}.')
                data = response.json()
            except requests.RequestException as exc:
                raise PipelineError('Could not contact the MAAP catalogue; check your connection.') from exc
            except ValueError as exc:
                raise PipelineError('The MAAP catalogue did not return valid JSON.') from exc
            for item in data.get('features', []):
                record = stac_record(item)
                if record['product_id'] and record['product_id'] not in seen:
                    records.append(record)
                    seen.add(record['product_id'])
            next_link = next((link for link in data.get('links', []) if link.get('rel') == 'next'), None)
            if not next_link:
                break
            url = urljoin(url, str(next_link.get('href') or CATALOG))
            method = str(next_link.get('method', 'GET')).upper()
            if method not in ('GET', 'POST'):
                raise PipelineError('Unsupported MAAP pagination method.')
            body = next_link.get('body') if method == 'POST' else None
    return records, bool(next_link)


def write_manifest(records: list[dict], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open('x', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=MANIFEST_FIELDS, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(records)
    except FileExistsError as exc:
        raise PipelineError(f'Manifest already exists: {output}. Choose a new filename.') from exc


def read_manifest(path: Path, stack_id: str | None = None) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        raise PipelineError(f'Manifest not found: {path}')
    with path.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    if stack_id:
        rows = [row for row in rows if row.get('stack_id', '') == stack_id]
    if not rows:
        raise PipelineError('No products found in the manifest for the requested stack.')
    warnings = []
    warnings.append('Stack completeness and coregistration must be verified against source metadata.')
    ids = [str(row.get('product_id') or '').strip() for row in rows]
    if any(not PRODUCT_ID.fullmatch(value) for value in ids):
        raise PipelineError('Each row must have a valid product_id containing only letters, digits, _ or -.')
    if len(set(ids)) != len(ids):
        raise PipelineError('Duplicate product IDs were found in the manifest.')
    stacks = {str(row.get('stack_id') or '').strip() for row in rows if str(row.get('stack_id') or '').strip()}
    if len(stacks) > 1:
        raise PipelineError(f'The manifest has {len(stacks)} stacks; select one with --stack-id.')
    if not stacks:
        warnings.append('Stack ID is absent; common origin and coregistration are not verified.')
    cycles = [str(row.get('repeat_cycle_id') or '').strip() for row in rows]
    if all(cycles):
        if len(set(cycles)) != len(cycles):
            raise PipelineError('Duplicate repeat cycle IDs were found in the selected stack.')
    else:
        warnings.append('Some repeat cycle IDs are missing; cycle consistency is not verified.')
    for field in ('orbit_state', 'instrument_mode'):
        values = {str(row.get(field) or '').strip().lower() for row in rows if str(row.get(field) or '').strip()}
        if len(values) > 1:
            raise PipelineError(f'The selected products disagree on {field}.')
        if any(not str(row.get(field) or '').strip() for row in rows):
            warnings.append(f'{field} is not recorded for every product.')
    primaries = [str(row.get('is_coregistration_primary') or '').strip().lower() for row in rows]
    if all(value in ('true', 'false', '1', '0') for value in primaries):
        count = sum(value in ('true', '1') for value in primaries)
        if count != 1:
            warnings.append(f'The manifest identifies {count} primary acquisitions; expected one.')
    else:
        warnings.append('Coregistration primary is not fully recorded; verify the source metadata.')

    def sort_key(row: dict) -> str:
        stamp = row.get('datetime') or row.get('coreg_start_time') or ''
        match = re.search(r'_(\d{8}T\d{6})_', row['product_id'])
        return stamp or (match.group(1) if match else row['product_id'])

    rows.sort(key=sort_key)
    return rows, warnings


def find_local(row: dict, kind: str, root: Path | None) -> Path | None:
    _, path_field, other_field, default_name = ASSETS[kind]
    product = row['product_id']
    if root is not None:
        directory = root / product
        if not directory.is_dir():
            return None
        candidates = []
        if (directory / default_name).is_file():
            candidates.append(directory / default_name)
        original = str(row.get(path_field) or row.get(other_field) or '').strip()
        if original:
            name = Path(original.replace('\\', '/')).name
            candidates.extend(p for p in directory.rglob(name) if p.is_file())
        unique = list(dict.fromkeys(path.resolve() for path in candidates))
        if len(unique) > 1:
            raise PipelineError(f'Multiple {kind} files for {product}; resolve the ambiguity.')
        return unique[0] if unique else None
    for field in (path_field, other_field):
        value = str(row.get(field) or '').strip()
        if value and Path(value).is_file():
            return Path(value).resolve()
    return None


def resolve_products(rows: list[dict], source: str, root: Path | None,
                     allow_incomplete: bool) -> tuple[list[dict], list[str]]:
    usable, incomplete = [], []
    for row in rows:
        result = dict(row)
        missing = []
        for kind, fields in ASSETS.items():
            if source == 'local':
                value = find_local(row, kind, root)
            else:
                value = str(row.get(fields[0]) or '').strip()
                if value:
                    public_url(value, host=ASSET_HOST)
            if not value:
                missing.append(kind)
            result[kind] = value
        if missing:
            incomplete.append(f"{row['product_id']}: {', '.join(missing)}")
        else:
            usable.append(result)
    if incomplete and not allow_incomplete:
        raise PipelineError('Missing assets for ' + '; '.join(incomplete) +
                            '. Restore them or explicitly use --allow-incomplete for a diagnostic only.')
    if len(usable) < 2:
        raise PipelineError(f'At least two complete acquisitions are needed; found {len(usable)}.')
    return usable, incomplete


def cache_file(url: str, target: Path, token: str | None) -> Path:
    public_url(url, host=ASSET_HOST)
    if target.is_file() and target.stat().st_size > 0:
        return target
    requests = dependency('requests')
    target.parent.mkdir(parents=True, exist_ok=True)
    headers = {'Authorization': f'Bearer {token}'} if token else {}
    temp_path = None
    try:
        with requests.get(url, headers=headers, stream=True, timeout=(15, 120)) as response:
            if response.status_code in (401, 403):
                raise PipelineError('MAAP denied access. Set MAAP_ACCESS_TOKEN to a valid temporary access token.')
            if not response.ok:
                raise PipelineError(f'MAAP asset request returned HTTP {response.status_code}.')
            if 'text/html' in response.headers.get('Content-Type', '').lower():
                raise PipelineError('MAAP returned an HTML page instead of a data asset.')
            expected = response.headers.get('Content-Length')
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.biomass-', suffix='.part', delete=False) as out:
                temp_path = Path(out.name)
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        out.write(chunk)
            if not temp_path.stat().st_size:
                raise PipelineError('MAAP returned an empty data asset.')
            if expected and expected.isdigit() and temp_path.stat().st_size != int(expected):
                raise PipelineError('The asset download ended before its advertised size was received.')
            os.replace(temp_path, target)
            temp_path = None
    except requests.RequestException as exc:
        raise PipelineError('MAAP asset download failed; check access and connection.') from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return target


def resolve_remote_assets(products: list[dict], source: str, cache: Path,
                          token: str | None) -> list[dict]:
    for item in products:
        folder = cache / item['product_id']
        # NetCDF needs a local LUT; only the image windows can be streamed.
        item['lut'] = cache_file(str(item['lut']), folder / 'lut.nc', token)
        if source == 'cache':
            for kind in ('amplitude', 'phase'):
                item[kind] = cache_file(str(item[kind]), folder / ASSETS[kind][3], token)
    return products


def normalise_power(power: np.ndarray) -> np.ndarray:
    power = np.asarray(power, dtype=float)
    if not np.isfinite(power).any() or np.nanmax(power) <= 0:
        raise PipelineError('The spectrum has no positive finite power.')
    return power / np.nanmax(power)


def beamform(y: np.ndarray, kz: np.ndarray, heights: np.ndarray) -> np.ndarray:
    matrix = np.exp(1j * kz[:, None] * heights[None, :])
    return normalise_power(np.abs(matrix.conj().T @ y) ** 2)


def capon(patch: np.ndarray, kz: np.ndarray, heights: np.ndarray,
          diagonal_loading: float) -> tuple[np.ndarray, int, float]:
    samples = patch.reshape(len(kz), -1)
    samples = samples[:, np.all(np.isfinite(samples), axis=0)]
    if samples.shape[1] < len(kz):
        raise PipelineError(f'Capon needs at least {len(kz)} valid neighbouring pixels; found {samples.shape[1]}.')
    covariance = samples @ samples.conj().T / samples.shape[1]
    scale = np.trace(covariance).real / len(kz)
    if not np.isfinite(scale) or scale <= 0:
        raise PipelineError('The covariance matrix has no finite positive power.')
    covariance += diagonal_loading * scale * np.eye(len(kz))
    matrix = np.exp(1j * kz[:, None] * heights[None, :])
    inverse = np.linalg.pinv(covariance)
    denom = np.real(np.sum(matrix.conj() * (inverse @ matrix), axis=0))
    power = np.divide(1.0, denom, out=np.full_like(denom, np.nan), where=denom > 0)
    return normalise_power(power), samples.shape[1], float(np.linalg.cond(covariance))


def image_to_lut(row: int, col: int, image_shape: tuple[int, int],
                 lut_shape: tuple[int, int]) -> tuple[int, int]:
    lut_row = min(int(row * lut_shape[0] / image_shape[0]), lut_shape[0] - 1)
    lut_col = min(int(col * lut_shape[1] / image_shape[1]), lut_shape[1] - 1)
    return lut_row, lut_col


def height_grid(low: float, high: float, step: float) -> np.ndarray:
    if not all(math.isfinite(x) for x in (low, high, step)) or step <= 0 or high <= low:
        raise PipelineError('Height grid requires finite min < max and a positive step.')
    count = int(math.floor((high - low) / step + 1e-9)) + 1
    if count < 2 or count > 100000:
        raise PipelineError('Height grid must contain between 2 and 100,000 points.')
    return low + np.arange(count) * step


def gcp_pixel(dataset, lon: float, lat: float) -> tuple[int, int]:
    from rasterio.transform import GCPTransformer
    from rasterio.warp import transform
    gcps, crs = dataset.gcps
    if gcps and crs is not None:
        x, y = transform('EPSG:4326', crs, [lon], [lat])
        with GCPTransformer(gcps) as transformer:
            rows, cols = transformer.rowcol(x, y)
        return int(rows[0]), int(cols[0])
    if dataset.crs is not None:
        x, y = transform('EPSG:4326', dataset.crs, [lon], [lat])
        row, col = dataset.index(x[0], y[0])
        return int(row), int(col)
    raise PipelineError('This raster has no usable georeferencing; use --pixel instead.')


def gcp_coordinates(dataset, row: int, col: int) -> tuple[float, float] | None:
    from rasterio.transform import GCPTransformer
    from rasterio.warp import transform
    gcps, crs = dataset.gcps
    if gcps and crs is not None:
        with GCPTransformer(gcps) as transformer:
            x, y = transformer.xy([row], [col])
    elif dataset.crs is not None:
        crs = dataset.crs
        px, py = dataset.xy(row, col)
        x, y = [px], [py]
    else:
        return None
    lon, lat = transform(crs, 'EPSG:4326', x, y)
    return float(lon[0]), float(lat[0])


def pixel_distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    hav = math.sin((lat2 - lat1) / 2) ** 2
    hav += math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371000.0 * 2 * math.asin(min(1.0, math.sqrt(hav)))


def band_index(dataset, requested: str) -> int:
    names = dataset.tags().get('PolarisationsSequence', '').upper().split()
    if names and len(names) == dataset.count:
        if requested not in names:
            raise PipelineError(f'Polarisation {requested} is not present; available: {", ".join(names)}.')
        return names.index(requested) + 1
    raise PipelineError('The raster does not identify its polarisation bands; cannot safely choose one.')


def reference_sample(path: Path, lon: float, lat: float, crs_override: str | None) -> dict:
    rasterio = dependency('rasterio')
    from rasterio.warp import transform
    with rasterio.open(path) as dataset:
        crs = dataset.crs or crs_override
        if crs is None:
            raise PipelineError('Reference raster has no CRS. Supply --reference-crs only if you know it.')
        x, y = transform('EPSG:4326', crs, [lon], [lat])
        row, col = dataset.index(x[0], y[0])
        if not (0 <= row < dataset.height and 0 <= col < dataset.width):
            return {'status': 'outside_reference_raster', 'value': None, 'crs': str(crs)}
        value = dataset.read(1, window=((row, row + 1), (col, col + 1)), masked=True)[0, 0]
        if np.ma.is_masked(value) or not np.isfinite(value):
            return {'status': 'no_data', 'value': None, 'crs': str(crs)}
        scaled = float(value) * dataset.scales[0] + dataset.offsets[0]
        if not math.isfinite(scaled):
            return {'status': 'no_data', 'value': None, 'crs': str(crs)}
        return {'status': 'sampled', 'value': scaled, 'crs': str(crs), 'band': 1,
                'units': dataset.units[0], 'scale': dataset.scales[0], 'offset': dataset.offsets[0]}


def run_profile(args, rows: list[dict], warnings: list[str]) -> dict:
    rasterio = dependency('rasterio')
    dependency('netCDF4')
    from netCDF4 import Dataset
    from rasterio.windows import Window
    if args.out.exists():
        raise PipelineError(f'Output path already exists: {args.out}. Choose a new directory.')
    if args.window < 1 or args.window > 101 or args.window % 2 == 0:
        raise PipelineError('The covariance window must be an odd number between 1 and 101.')
    if not math.isfinite(args.loading) or args.loading <= 0:
        raise PipelineError('Diagonal loading must be finite and greater than zero.')
    heights = height_grid(args.height_min, args.height_max, args.height_step)
    products, incomplete = resolve_products(rows, args.source, args.data_root, args.allow_incomplete)
    if incomplete:
        warnings.append(f'Incomplete diagnostic: omitted {len(incomplete)} acquisitions from the requested manifest.')
    if args.source != 'local':
        token = os.environ.get('MAAP_ACCESS_TOKEN')
        if token and ('\n' in token or '\r' in token):
            raise PipelineError('MAAP_ACCESS_TOKEN must not contain newline characters.')
        if args.source == 'stream' and token:
            version = tuple(int(part) for part in rasterio.__gdal_version__.split('.')[:2])
            if version < (3, 10):
                raise PipelineError('Authenticated streaming requires GDAL >= 3.10. Use --source cache instead.')
        products = resolve_remote_assets(products, args.source, args.cache_dir, token)
    else:
        token = None
    env = {'GDAL_DISABLE_READDIR_ON_OPEN': 'EMPTY_DIR', 'CPL_CURL_VERBOSE': 'NO',
           'CPL_DEBUG': 'OFF', 'CPL_VSIL_CURL_AUTHORIZATION_HEADER_ALLOWED_IF_REDIRECT': 'NO'}
    if args.source == 'stream' and token:
        env['GDAL_HTTP_HEADERS'] = f'Authorization: Bearer {token}'
    patch_data, kz, geometry, gcp_geo = [], [], None, None
    image_shape = lut_shape = None
    selected_pixel = None
    radius = args.window // 2
    with rasterio.Env(**env):
        for item in products:
            with rasterio.open(str(item['amplitude'])) as amplitude, rasterio.open(str(item['phase'])) as phase:
                if (amplitude.height, amplitude.width, amplitude.count) != (phase.height, phase.width, phase.count):
                    raise PipelineError(f"Amplitude and phase shapes differ for {item['product_id']}.")
                if image_shape is None:
                    image_shape = (amplitude.height, amplitude.width)
                    if args.pixel:
                        selected_pixel = tuple(args.pixel)
                    else:
                        lon, lat = args.lonlat
                        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                            raise PipelineError('--lonlat must contain valid longitude and latitude.')
                        selected_pixel = gcp_pixel(amplitude, lon, lat)
                    row, col = selected_pixel
                    if not (radius <= row < amplitude.height - radius and radius <= col < amplitude.width - radius):
                        raise PipelineError('The requested pixel or its covariance window falls outside the raster.')
                    gcp_geo = gcp_coordinates(amplitude, row, col)
                elif image_shape != (amplitude.height, amplitude.width):
                    raise PipelineError('Acquisition raster dimensions differ; coregistration cannot be assumed.')
                band = band_index(amplitude, args.polarisation)
                if band_index(phase, args.polarisation) != band:
                    raise PipelineError('Amplitude and phase polarisation band order differs.')
                row, col = selected_pixel
                window = Window(col - radius, row - radius, args.window, args.window)
                a = amplitude.read(band, window=window, masked=True).astype(np.float64)
                p = phase.read(band, window=window, masked=True).astype(np.float64)
                a = np.ma.filled(a, np.nan) * amplitude.scales[band - 1] + amplitude.offsets[band - 1]
                p = np.ma.filled(p, np.nan) * phase.scales[band - 1] + phase.offsets[band - 1]
                a[a < 0] = np.nan
                if args.phase_units == 'degrees':
                    p = np.deg2rad(p)
                elif np.any(np.abs(p[np.isfinite(p)]) > 2 * np.pi + 0.1):
                    warnings.append(f"Phase values for {item['product_id']} exceed 2π; verify units and wrapping.")
                with np.errstate(invalid='ignore'):
                    patch_data.append(a * np.exp(1j * p))
            with Dataset(str(item['lut'])) as nc:
                try:
                    variable = nc.groups['coregistration'].variables['waveNumbers']
                except KeyError as exc:
                    raise PipelineError(f"LUT has no coregistration/waveNumbers: {item['product_id']}") from exc
                if len(variable.shape) != 2:
                    raise PipelineError('Expected a two-dimensional vertical-wavenumber LUT.')
                if lut_shape is None:
                    lut_shape = variable.shape
                elif variable.shape != lut_shape:
                    raise PipelineError('Acquisition LUT dimensions differ.')
                lut_row, lut_col = image_to_lut(row, col, image_shape, lut_shape)
                value = variable[lut_row, lut_col]
                if np.ma.is_masked(value) or not np.isfinite(value):
                    raise PipelineError(f"Missing vertical wavenumber for {item['product_id']} at the selected point.")
                units = str(getattr(variable, 'units', '')).lower().replace(' ', '')
                if units not in ('rad/m', 'radm-1', 'radm^-1'):
                    warnings.append(f"Check waveNumbers units for {item['product_id']}: {units or 'not specified'}.")
                kz.append(float(value))
                if geometry is None:
                    try:
                        group = nc.groups['geometry']
                        lat = group.variables['latitude'][lut_row, lut_col]
                        lon = group.variables['longitude'][lut_row, lut_col]
                        if (not np.ma.is_masked(lat) and not np.ma.is_masked(lon)
                                and np.isfinite(lat) and np.isfinite(lon)
                                and abs(lat) <= 90 and abs(lon) <= 180):
                            geometry = (float(lon), float(lat))
                    except KeyError:
                        pass
    stack = np.stack(patch_data)
    kz_array = np.asarray(kz, dtype=float)
    center = stack[:, radius, radius]
    if not np.isfinite(center).all():
        raise PipelineError('The selected pixel has invalid amplitude or phase in at least one acquisition.')
    if np.ptp(kz_array) < 1e-8:
        warnings.append('Vertical wavenumbers are nearly identical; height discrimination is likely weak.')
    bf = beamform(center, kz_array, heights)
    cp, valid_pixels, condition = capon(stack, kz_array, heights, args.loading)
    if not np.isfinite(condition):
        condition = None
        warnings.append('The covariance condition number is not finite.')
    elif condition > 1e8:
        warnings.append('The covariance matrix is poorly conditioned; interpret Capon cautiously.')
    warnings.append('LUT-to-image mapping uses proportional scaling from the exploratory notebooks; it is unvalidated.')
    warnings.append('Profile peaks are relative-height hypotheses, not validated canopy-height estimates.')
    separation = None
    if geometry and gcp_geo:
        separation = pixel_distance_m(geometry, gcp_geo)
        if separation > 100:
            warnings.append('GCP and proportional LUT positions differ by more than 100 m; investigate alignment.')
    reference = None
    if args.reference_raster:
        if geometry is None:
            raise PipelineError('LUT latitude/longitude is unavailable for reference sampling.')
        reference = reference_sample(args.reference_raster, *geometry, args.reference_crs)
        reference['interpretation'] = (
            'Sampled at the approximate LUT coordinate. A single reference value and a TomoSAR peak '
            'are not equivalent measurements and do not establish accuracy.'
        )
    return {
        'manifest_products': len(rows), 'processed_products': len(products),
        'product_ids': [item['product_id'] for item in products],
        'omitted_products': incomplete, 'source': args.source,
        'pixel_row': row, 'pixel_column': col, 'covariance_window': args.window,
        'polarisation': args.polarisation, 'phase_units_assumed': args.phase_units,
        'image_shape': list(image_shape), 'lut_shape': list(lut_shape),
        'lut_row': lut_row, 'lut_column': lut_col,
        'approximate_lut_lon_lat': list(geometry) if geometry else None,
        'gcp_lon_lat': list(gcp_geo) if gcp_geo else None,
        'gcp_to_lut_distance_m': separation,
        'wave_numbers_rad_per_m': kz, 'wave_number_span_rad_per_m': float(np.ptp(kz_array)),
        'valid_covariance_pixels': valid_pixels, 'diagonal_loading': args.loading,
        'covariance_condition_number': condition,
        'beamforming_peak_relative_height_m': float(heights[np.nanargmax(bf)]),
        'capon_peak_relative_height_m': float(heights[np.nanargmax(cp)]),
        'reference_raster': reference, 'warnings': list(dict.fromkeys(warnings)),
        '_heights': heights, '_beamforming': bf, '_capon': cp,
    }


def save_profile(result: dict, output: Path) -> None:
    matplotlib = dependency('matplotlib')
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    heights = result.pop('_heights')
    beamforming = result.pop('_beamforming')
    capon_values = result.pop('_capon')
    try:
        output.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise PipelineError(f'Output path already exists: {output}. Choose a new directory.') from exc
    with (output / 'profile.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['relative_height_m', 'beamforming_normalised', 'capon_normalised'])
        writer.writerows(zip(heights, beamforming, capon_values))
    result['software'] = {
        'python': sys.version.split()[0], 'numpy': np.__version__,
        'rasterio': dependency('rasterio').__version__, 'netCDF4': dependency('netCDF4').__version__,
    }
    (output / 'report.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(heights, beamforming, label='Beamforming')
    ax.plot(heights, capon_values, label='Capon')
    ax.set_xlabel('Relative height (m)')
    ax.set_ylabel('Normalised power')
    ax.set_title('Exploratory TomoSAR profiles — not validated canopy height')
    ax.grid(True, alpha=.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output / 'profile.png', dpi=150)
    plt.close(fig)


def self_test() -> None:
    kz = np.array([-0.12, -0.04, 0.035, 0.105])
    heights = height_grid(-20, 80, 1)
    truth = 20.0
    vector = np.exp(1j * kz * truth)
    phases = np.random.default_rng(42).uniform(-np.pi, np.pi, 49)
    patch = (vector[:, None] * np.exp(1j * phases)).reshape(len(kz), 7, 7)
    bf = beamform(vector, kz, heights)
    cp, samples, _ = capon(patch, kz, heights, 1e-3)
    bf_peak, cp_peak = heights[np.argmax(bf)], heights[np.nanargmax(cp)]
    if bf_peak != truth or cp_peak != truth or samples != 49:
        raise PipelineError('The synthetic single-scatterer check failed.')
    print('Synthetic single-scatterer check passed: beamforming and Capon peak at 20 m.')
    print('This does not validate real-data geolocation or canopy-height accuracy.')


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    search = commands.add_parser('search', help='Search the ESA MAAP catalogue and save a CSV manifest.')
    search.add_argument('--bbox', nargs=4, type=float, required=True, metavar=('WEST', 'SOUTH', 'EAST', 'NORTH'))
    search.add_argument('--start', type=parse_date, required=True, help='First day, YYYY-MM-DD.')
    search.add_argument('--end', type=parse_date, required=True, help='Last day, YYYY-MM-DD.')
    search.add_argument('--out', type=Path, required=True, help='New CSV filename; existing files are not overwritten.')
    search.add_argument('--page-size', type=int, default=100)
    search.add_argument('--max-pages', type=int, default=20)

    def manifest_options(command):
        command.add_argument('--manifest', type=Path, required=True)
        command.add_argument('--stack-id', help='Select one stack when the manifest contains several.')
        command.add_argument('--source', choices=('local', 'stream', 'cache'), default='local')
        command.add_argument('--data-root', type=Path, help='Directory containing product-ID folders for local data.')

    inspect = commands.add_parser('inspect', help='Check the manifest and locate assets without downloading.')
    manifest_options(inspect)
    run = commands.add_parser('run', help='Calculate a single-pixel profile and optional reference sample.')
    manifest_options(run)
    where = run.add_mutually_exclusive_group(required=True)
    where.add_argument('--pixel', nargs=2, type=int, metavar=('ROW', 'COL'))
    where.add_argument('--lonlat', nargs=2, type=float, metavar=('LON', 'LAT'))
    run.add_argument('--out', type=Path, required=True, help='New output directory; never overwrites an existing one.')
    run.add_argument('--cache-dir', type=Path, default=Path('data/raw/maap-cache'))
    run.add_argument('--allow-incomplete', action='store_true',
                     help='Explicitly run a diagnostic with available products; not equivalent to the full stack.')
    run.add_argument('--window', type=int, default=7, help='Odd covariance window width in pixels; default 7.')
    run.add_argument('--polarisation', choices=('HH', 'HV', 'VH', 'VV'), default='HH')
    run.add_argument('--phase-units', choices=('radians', 'degrees'), default='radians')
    run.add_argument('--height-min', type=float, default=-20.0)
    run.add_argument('--height-max', type=float, default=80.0)
    run.add_argument('--height-step', type=float, default=0.5)
    run.add_argument('--loading', type=float, default=1e-3, help='Relative Capon diagonal loading.')
    run.add_argument('--reference-raster', type=Path, help='Optional local single-band reference raster.')
    run.add_argument('--reference-crs', help='Known CRS only when the reference raster has none, e.g. EPSG:32732.')
    commands.add_parser('self-test', help='Run a synthetic single-scatterer calculation check.')
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == 'self-test':
            self_test()
            return 0
        if args.command == 'search':
            records, truncated = search_catalogue(args.bbox, args.start, args.end, args.page_size, args.max_pages)
            write_manifest(records, args.out)
            stacks = {}
            for record in records:
                name = record['stack_id'] or '(missing stack ID)'
                stacks[name] = stacks.get(name, 0) + 1
            print(f'Saved {len(records)} products across {len(stacks)} stack IDs to {args.out}.')
            for stack, count in sorted(stacks.items(), key=lambda pair: (-pair[1], pair[0]))[:15]:
                print(f'  {count:4d} products  {stack}')
            if truncated:
                print('Search is incomplete: more pages exist. Increase --max-pages and use a new output path.')
                return 2
            return 0
        rows, warnings = read_manifest(args.manifest, args.stack_id)
        if args.command == 'inspect':
            print(f'Manifest contains {len(rows)} acquisitions.')
            for row in rows:
                missing = []
                for kind, fields in ASSETS.items():
                    available = find_local(row, kind, args.data_root) if args.source == 'local' else row.get(fields[0])
                    if not available:
                        missing.append(kind)
                print(f"  {row['product_id']}: " + ('missing ' + ', '.join(missing) if missing else 'all assets listed'))
            if args.source != 'local':
                print('Remote links were not accessed or authenticated during inspection.')
            for warning in warnings:
                print('WARNING:', warning)
            return 0
        result = run_profile(args, rows, warnings)
        save_profile(result, args.out)
        print(f"Processed {result['processed_products']}/{result['manifest_products']} acquisitions.")
        print(f"Beamforming peak: {result['beamforming_peak_relative_height_m']:.2f} m relative height.")
        print(f"Capon peak: {result['capon_peak_relative_height_m']:.2f} m relative height.")
        for warning in result['warnings']:
            print('WARNING:', warning)
        print(f'Wrote profile.csv, profile.png and report.json to {args.out}.')
        return 0
    except (PipelineError, OSError, ValueError, np.linalg.LinAlgError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
