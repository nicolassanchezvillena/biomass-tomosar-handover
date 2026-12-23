"""Run a small, reproducible subset of notebooks 6 and 18.

This is a clean baseline, not a reproduction of every report result. It needs
only NumPy, pandas, and the recovered supervised table; no raw rasters or
network access are required. See the project README for interpretation.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / 'data' / 'tables' / 'biomass_lvis_supervised_ml_dataset.csv'
FEATURES = {
    'complex_only': [f'{part}_{i}' for part in ('real', 'imag') for i in range(1, 8)],
    'amp_phase': [f'{part}_{i}' for part in ('amp', 'phase') for i in range(1, 8)],
    'complex_plus_kz': [f'{part}_{i}' for part in ('real', 'imag', 'kz') for i in range(1, 8)],
    'all_biomass_features': (
        [f'{part}_{i}' for part in ('amp', 'phase', 'real', 'imag', 'kz') for i in range(1, 8)]
        + ['incidence_angle_deg', 'elevation_angle_deg']
    ),
}
TARGETS = ('lvis_rh98_m', 'lvis_rh100_m')


def make_splits(data, seed, block_size):
    """Stratify the random split by RH98 bin; hold out whole spatial blocks."""
    if data[['rh98_bin', 'lut_row', 'lut_col']].isna().any().any():
        raise ValueError('Split columns rh98_bin, lut_row and lut_col must be present for every row')
    n = len(data)
    if n < 4:
        raise ValueError('At least four rows are needed')
    blocks = (data['lut_row'].astype(int) // block_size).astype(str) + '_' + (
        data['lut_col'].astype(int) // block_size).astype(str)
    rng = np.random.default_rng(seed)
    random_test = []
    bins = data['rh98_bin'].astype(str).to_numpy()
    for name in sorted(set(bins)):
        positions = np.flatnonzero(bins == name)
        if len(positions) < 2:
            raise ValueError(f'RH98 bin {name!r} needs at least two samples')
        count = min(len(positions) - 1, max(1, int(round(0.25 * len(positions)))))
        random_test.extend(rng.permutation(positions)[:count])
    random_mask = np.zeros(n, dtype=bool)
    random_mask[random_test] = True

    group_names = np.array(sorted(blocks.unique()))
    if len(group_names) < 2:
        raise ValueError('At least two distinct spatial blocks are needed')
    count = min(len(group_names) - 1, max(1, int(np.ceil(0.25 * len(group_names)))))
    selected = np.random.default_rng(seed).permutation(group_names)[:count]
    spatial_mask = blocks.isin(selected).to_numpy()
    return {'random_stratified': random_mask, 'spatial_block': spatial_mask}, blocks


def regression_metrics(actual, predicted):
    error = predicted - actual
    denominator = np.sum((actual - actual.mean()) ** 2)
    correlation = None
    if np.std(actual) > 0 and np.std(predicted) > 1e-12:
        correlation = float(np.corrcoef(actual, predicted)[0, 1])
    return {
        'mae_m': float(np.mean(np.abs(error))),
        'rmse_m': float(np.sqrt(np.mean(error ** 2))),
        'r2': float(1 - np.sum(error ** 2) / denominator) if denominator > 0 else None,
        'pearson_r': correlation,
    }


def ridge_predict(x_train, y_train, x_test, alpha):
    """Standardise on training data only; do not penalise the intercept."""
    means = x_train.mean(axis=0)
    scales = x_train.std(axis=0)
    scales[scales == 0] = 1.0
    train = (x_train - means) / scales
    test = (x_test - means) / scales
    intercept = y_train.mean()
    weights = np.linalg.solve(train.T @ train + alpha * np.eye(train.shape[1]),
                              train.T @ (y_train - intercept))
    return intercept + test @ weights


def synthetic_checks(seed):
    """Noiseless one-scatterer check using the steering convention in notebook 6."""
    kz = np.array([-0.12, -0.04, 0.035, 0.105])
    heights = np.arange(-20.0, 81.0, 1.0)
    steering = np.exp(1j * kz[:, None] * heights[None, :])
    rng = np.random.default_rng(seed)
    rows = []
    for truth in (-10., 0., 10., 20., 40., 70.):
        y = np.exp(1j * kz * truth)
        beam = np.abs(steering.conj().T @ y) ** 2
        patch = y[:, None] * np.exp(1j * rng.uniform(-np.pi, np.pi, 81))[None, :]
        covariance = patch @ patch.conj().T / patch.shape[1]
        covariance += (1e-3 * np.trace(covariance).real / len(kz)) * np.eye(len(kz))
        inv = np.linalg.pinv(covariance)
        denominator = np.real(np.sum(steering.conj() * (inv @ steering), axis=0))
        capon = np.divide(1., denominator, out=np.full_like(denominator, np.nan), where=denominator > 0)
        rows.append({'true_height_m': truth, 'beamforming_peak_m': float(heights[np.nanargmax(beam)]),
                     'capon_peak_m': float(heights[np.nanargmax(capon)])})
    return pd.DataFrame(rows)


def evaluate(data, seed, block_size, alpha):
    needed = {'rh98_bin', 'lut_row', 'lut_col', *TARGETS}
    for columns in FEATURES.values():
        needed.update(columns)
    missing = sorted(needed - set(data.columns))
    if missing:
        raise ValueError(f'Missing required columns: {", ".join(missing)}')
    masks, blocks = make_splits(data, seed, block_size)
    results, predictions = [], []
    for split, test_mask in masks.items():
        if split == 'spatial_block':
            assert set(blocks[test_mask]).isdisjoint(set(blocks[~test_mask]))
        for target in TARGETS:
            for feature_set, columns in FEATURES.items():
                x = data[columns].apply(pd.to_numeric, errors='coerce').to_numpy(dtype=float)
                y = pd.to_numeric(data[target], errors='coerce').to_numpy(dtype=float)
                valid = np.isfinite(y) & np.isfinite(x).all(axis=1)
                train, test = valid & ~test_mask, valid & test_mask
                if train.sum() < 2 or test.sum() < 2:
                    raise ValueError(f'Not enough valid rows for {split}/{target}/{feature_set}')
                y_train, y_test = y[train], y[test]
                models = {
                    'mean_baseline': np.full(len(y_test), y_train.mean()),
                    'ridge': ridge_predict(x[train], y_train, x[test], alpha),
                }
                for model, predicted in models.items():
                    results.append({'split': split, 'target': target, 'feature_set': feature_set,
                                    'model': model, 'n_train': int(train.sum()), 'n_test': int(test.sum()),
                                    **regression_metrics(y_test, predicted)})
                    for row_id, true, estimate, block in zip(np.flatnonzero(test), y_test, predicted, blocks[test]):
                        predictions.append({'split': split, 'target': target, 'feature_set': feature_set,
                                            'model': model, 'row_index': int(row_id), 'spatial_block': block,
                                            'true_height_m': float(true), 'predicted_height_m': float(estimate)})
    return pd.DataFrame(results), pd.DataFrame(predictions)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', type=Path, default=DEFAULT_DATA)
    p.add_argument('--output-dir', type=Path, default=ROOT / 'results' / 'baselines')
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--block-size', type=int, default=10)
    p.add_argument('--ridge-alpha', type=float, default=1.0)
    args = p.parse_args()
    if args.block_size < 1 or args.ridge_alpha <= 0:
        p.error('--block-size and --ridge-alpha must be positive')
    if not args.dataset.is_file():
        p.error(f'Dataset not found: {args.dataset}')
    data = pd.read_csv(args.dataset)
    metrics, predictions = evaluate(data, args.seed, args.block_size, args.ridge_alpha)
    synthetic = synthetic_checks(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(args.output_dir / 'height_metrics.csv', index=False)
    predictions.to_csv(args.output_dir / 'height_predictions.csv', index=False)
    synthetic.to_csv(args.output_dir / 'synthetic_single_scatterer.csv', index=False)
    info = {'dataset_sha256': hashlib.sha256(args.dataset.read_bytes()).hexdigest(), 'rows': len(data),
            'seed': args.seed, 'block_size': args.block_size, 'ridge_alpha': args.ridge_alpha,
            'note': 'Simplified notebook 6/18 baselines; split implementation differs from scikit-learn.'}
    (args.output_dir / 'run_info.json').write_text(json.dumps(info, indent=2) + '\n')
    print(f'Completed {len(synthetic)} synthetic checks and {len(metrics)} regression evaluations.')
    print(f'Results: {args.output_dir.resolve()}')


if __name__ == '__main__':
    main()
