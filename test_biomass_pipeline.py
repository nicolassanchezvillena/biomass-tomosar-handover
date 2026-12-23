"""Small, self-contained checks for the BIOMASS research pipeline.

Run with: python -m unittest -v test_biomass_pipeline
These tests do not establish scientific validity on real acquisitions.
"""
import csv
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import netCDF4
import numpy as np
import rasterio
from rasterio.transform import from_origin

import biomass_pipeline as pipeline


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifest = self.root / 'stack.csv'
        self.rows = []
        for index, kz in enumerate((-0.12, -0.04, 0.035, 0.105)):
            product_id = f'ACQUISITION_{index}'
            folder = self.root / product_id
            folder.mkdir()
            # Each polarisation has a distinct synthetic peak, exercising band selection.
            heights = (20, 30, 40, 50)
            profile = {'driver': 'GTiff', 'height': 9, 'width': 9, 'count': 4,
                       'dtype': 'float32', 'crs': 'EPSG:4326',
                       'transform': from_origin(10, 1, .001, .001), 'nodata': -9999}
            for kind in ('i_abs.tiff', 'i_phase.tiff'):
                with rasterio.open(folder / kind, 'w', **profile) as image:
                    image.update_tags(PolarisationsSequence='HH HV VH VV')
                    for band, height in enumerate(heights, 1):
                        value = 1.0 if kind == 'i_abs.tiff' else kz * height
                        image.write(np.full((9, 9), value, dtype='float32'), band)
            with netCDF4.Dataset(folder / 'lut.nc', 'w') as lut:
                lut.createDimension('y', 9)
                lut.createDimension('x', 9)
                coreg = lut.createGroup('coregistration')
                wave = coreg.createVariable('waveNumbers', 'f4', ('y', 'x'))
                wave.units = 'rad/m'
                wave[:] = kz
                geo = lut.createGroup('geometry')
                geo.createVariable('latitude', 'f8', ('y', 'x'))[:] = .9955
                geo.createVariable('longitude', 'f8', ('y', 'x'))[:] = 10.0045
            self.rows.append({'product_id': product_id, 'stack_id': 'STACK_A',
                              'repeat_cycle_id': str(index + 1),
                              'is_coregistration_primary': str(index == 0),
                              'orbit_state': 'ascending', 'instrument_mode': 'SM'})
        self.write_rows()

    def tearDown(self):
        self.temp.cleanup()

    def write_rows(self):
        with self.manifest.open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=self.rows[0].keys())
            writer.writeheader()
            writer.writerows(self.rows)

    def arguments(self, *extra, output='result'):
        return ['run', '--manifest', str(self.manifest), '--data-root', str(self.root),
                '--pixel', '4', '4', '--out', str(self.root / output), *extra]

    def test_local_run_selects_polarisation_and_refuses_overwrite(self):
        self.assertEqual(pipeline.main(self.arguments('--polarisation', 'HV')), 0)
        result = json.loads((self.root / 'result' / 'report.json').read_text())
        self.assertEqual(result['processed_products'], 4)
        self.assertAlmostEqual(result['beamforming_peak_relative_height_m'], 30, delta=.5)
        self.assertAlmostEqual(result['capon_peak_relative_height_m'], 30, delta=.5)
        self.assertEqual(result['valid_covariance_pixels'], 49)
        self.assertTrue((self.root / 'result' / 'profile.png').is_file())
        self.assertEqual(pipeline.main(self.arguments()), 2)

    def test_missing_data_requires_explicit_partial_diagnostic(self):
        (self.root / 'ACQUISITION_0' / 'lut.nc').unlink()
        self.assertEqual(pipeline.main(self.arguments()), 2)
        self.assertFalse((self.root / 'result').exists())
        self.assertEqual(pipeline.main(self.arguments('--allow-incomplete')), 0)
        result = json.loads((self.root / 'result' / 'report.json').read_text())
        self.assertEqual((result['processed_products'], result['manifest_products']), (3, 4))
        self.assertEqual(len(result['omitted_products']), 1)

    def test_invalid_stack_and_outside_window_fail_without_output(self):
        self.rows[-1]['stack_id'] = 'STACK_B'
        self.write_rows()
        self.assertEqual(pipeline.main(self.arguments()), 2)
        self.rows[-1]['stack_id'] = 'STACK_A'
        self.write_rows()
        self.assertEqual(pipeline.main(['run', '--manifest', str(self.manifest), '--data-root',
                                       str(self.root), '--pixel', '0', '0', '--out',
                                       str(self.root / 'result')]), 2)
        self.assertFalse((self.root / 'result').exists())

    def test_affine_location_and_reference_scale(self):
        image = self.root / 'ACQUISITION_0' / 'i_abs.tiff'
        with rasterio.open(image) as dataset:
            self.assertEqual(pipeline.gcp_pixel(dataset, 10.0045, .9955), (4, 4))
            lon, lat = pipeline.gcp_coordinates(dataset, 4, 4)
            self.assertAlmostEqual(lon, 10.0045)
            self.assertAlmostEqual(lat, .9955)
        reference = self.root / 'reference.tiff'
        with rasterio.open(reference, 'w', driver='GTiff', height=9, width=9, count=1,
                           dtype='int16', crs='EPSG:4326',
                           transform=from_origin(10, 1, .001, .001)) as dataset:
            dataset.write(np.full((9, 9), 20, dtype='int16'), 1)
            dataset.scales = (0.5,)
            dataset.offsets = (2,)
        self.assertEqual(pipeline.reference_sample(reference, 10.0045, .9955, None)['value'], 12)

    def test_catalogue_pagination_and_no_signed_asset_urls(self):
        def item(identifier):
            return {'id': identifier, 'properties': {'eofeos:stack_id': 'A'}, 'assets': {}}
        pages = [SimpleNamespace(status_code=200, json=lambda: {
            'features': [item('A')], 'links': [{'rel': 'next', 'href': pipeline.CATALOG,
                                               'method': 'POST', 'body': {'token': 'next'}}]}),
                 SimpleNamespace(status_code=200, json=lambda: {'features': [item('B')], 'links': []})]
        class FakeSession:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def request(self, method, url, **kwargs): return pages.pop(0)
        with patch('requests.Session', FakeSession):
            records, truncated = pipeline.search_catalogue([10, 0, 11, 1], dt.date(2025, 1, 1),
                                                           dt.date(2025, 1, 2))
        self.assertEqual([row['product_id'] for row in records], ['A', 'B'])
        self.assertFalse(truncated)
        with self.assertRaises(pipeline.PipelineError):
            pipeline.public_url('https://catalog.maap.eo.esa.int/data?token=secret', host=pipeline.ASSET_HOST)
        with self.assertRaises(pipeline.PipelineError):
            pipeline.public_url('https://other.example/data', host=pipeline.ASSET_HOST)

    def test_failed_cache_download_leaves_no_partial_asset(self):
        class Response:
            status_code = 200
            ok = True
            headers = {'Content-Length': '10'}
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def iter_content(self, chunk_size): yield b'short'
        target = self.root / 'cache' / 'lut.nc'
        with patch('requests.get', return_value=Response()):
            with self.assertRaises(pipeline.PipelineError):
                pipeline.cache_file('https://catalog.maap.eo.esa.int/data/file.nc', target, 'secret')
        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
