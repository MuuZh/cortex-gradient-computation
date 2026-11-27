"""Step 3 (once per dataset): group template, Procrustes alignment and the scan-level gradient measures.

Input: a scan table (CSV with columns name, subject, condition) and the outputs of embed_scan.py for every scan of
the dataset (both conditions of every participant). The mean Fisher-z FC of all scans gives a group embedding,
oriented so that the Default network lies above the Visual and Somatomotor networks on the first gradient; every
scan's 10 gradients are aligned to it by generalized Procrustes analysis (10 iterations, no scaling).
Output:
  <out>/aligned/<name>.npz      aligned gradients and rotation
  <out>/reference.npz           initial group embedding and final mean (template)
  <out>/network_order.csv       networks ranked by their mean on the template's first gradient
  <out>/gradient_metrics.csv    per scan: gradient range (G1_range), gradient dispersion (G3_dispersion, t = 1),
                                gradient slope (network_rank_slope) and network means of the aligned first gradient

Example:
  python scripts/align_group.py --scans scans_dmt.csv --embeddings results/gradients/embeddings \
      --mapping results/gradients/vertex_mapping.csv --name DMT20 --out results/gradients/DMT
"""
import argparse
import gc
from pathlib import Path

import numpy as np
import pandas as pd

from cortexgradient.numerics import affinity, diffusion, align
from cortexgradient.metrics import g1_range, g3_dispersion, network_order, network_rank_slope
from embed_scan import seed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--scans', required=True, type=Path, help='CSV with columns name, subject, condition')
    ap.add_argument('--embeddings', required=True, type=Path, help='folder with <name>_embedding.npz and <name>_fc.npy')
    ap.add_argument('--mapping', required=True, type=Path)
    ap.add_argument('--name', required=True, help='dataset label; seeds the group embedding (manuscript: DMT20, LSD14)')
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    scans = pd.read_csv(args.scans)
    mapping = pd.read_csv(args.mapping)
    net = mapping.network.to_numpy()
    raw, embeddings = [], []
    z = np.zeros((len(mapping), len(mapping)), np.float64)
    for name in scans.name:
        e = np.load(args.embeddings / (name + '_embedding.npz'))
        embeddings.append(e)
        raw.append(e['embedding'])
        z += np.load(args.embeddings / (name + '_fc.npy'), mmap_mode='r') / len(scans)
    K, _ = affinity(z)
    del z
    gc.collect()
    d = diffusion(K, seed(args.name, 'pooled') % (2 ** 32))
    del K
    gc.collect()
    initial = d['embedding']
    unimodal, transmodal = np.isin(net, ['Vis', 'SomMot']), net == 'Default'
    initial[:, 0] *= 1 if initial[transmodal, 0].mean() > initial[unimodal, 0].mean() else -1
    aligned, rotations, final, _, _ = align([x[:, :10] for x in raw], initial[:, :10], 10)
    (args.out / 'aligned').mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out / 'reference.npz', initial=initial[:, :10], final_mean=final)
    order = network_order(final[:, 0], net)
    pd.DataFrame(dict(network=order, rank=range(1, 8))).to_csv(args.out / 'network_order.csv', index=False)
    rows = []
    for s, e, y, r in zip(scans.itertuples(), embeddings, aligned, rotations):
        np.savez_compressed(args.out / 'aligned' / (s.name + '.npz'), aligned=y, rotation=r)
        rows.append(dict(name=s.name, subject=s.subject, condition=s.condition, **g1_range(y),
                         G3_dispersion=g3_dispersion(e, 1), **network_rank_slope(y[:, 0], net, order)))
    pd.DataFrame(rows).to_csv(args.out / 'gradient_metrics.csv', index=False)
    print(len(rows), 'scans aligned; network order', order)


if __name__ == '__main__':
    main()
