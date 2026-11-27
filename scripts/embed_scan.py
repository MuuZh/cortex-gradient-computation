"""Step 2 (once per scan): the scan's own functional gradients.

The time series of the mapped vertices give a Fisher-z FC matrix (10,000 x 10,000), a sparse cosine affinity
(top 10% of each row) and a diffusion-map embedding (100 eigenpairs, 10 gradients). Output:
  <out>/<name>_embedding.npz   embedding (10 gradients), eigenvalues, diffusion_weights, right_eigenvectors
  <out>/<name>_fc.npy          Fisher-z FC (needed once by align_group.py for the group template)

The Lanczos start vector is drawn from a seed derived from --name (SHA-256 of "20261102|<name>|full"); the
manuscript used names of the form DMT_S01_Drug. Another seed changes the result only within solver tolerance.

Example:
  python scripts/embed_scan.py --cifti sub-01_drug.dtseries.nii --mapping results/gradients/vertex_mapping.csv \
      --name DMT_S01_Drug --out results/gradients/embeddings
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from cortexgradient.numerics import pearson_z, affinity, diffusion
from cortexgradient.vertices import scan_matrix


def seed(*parts):
    return int.from_bytes(hashlib.sha256('|'.join(map(str, (20261102,) + parts)).encode()).digest()[:8], 'little')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cifti', required=True, type=Path)
    ap.add_argument('--mapping', required=True, type=Path)
    ap.add_argument('--name', required=True)
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    mapping = pd.read_csv(args.mapping)
    x = scan_matrix(args.cifti, mapping)
    z = pearson_z(x)
    K, qc = affinity(z)
    d = diffusion(K, seed(args.name, 'full') % (2 ** 32))
    args.out.mkdir(parents=True, exist_ok=True)
    np.save(args.out / (args.name + '_fc.npy'), z)
    np.savez_compressed(args.out / (args.name + '_embedding.npz'), **{k: v for k, v in d.items() if isinstance(v, np.ndarray)})
    print(args.name, 'frames', len(x), 'eigen residual', d['residual'])


if __name__ == '__main__':
    main()
