"""Step 1 (once per dataset): choose the 10,000 vertices (5000 per hemisphere) on which gradients are computed.

Input: all CIFTI dense time series of the dataset (every participant and session), the Schaefer-400 7-network
dlabel atlas and the fs_LR 32k sphere and midthickness surfaces. Output: a vertex mapping CSV.

Example:
  python scripts/select_vertices.py --cifti data/*.dtseries.nii \
      --atlas Schaefer2018_400Parcels_7Networks_order.dlabel.nii \
      --sphere tpl-fsLR_den-32k_hemi-L_sphere.surf.gii tpl-fsLR_den-32k_hemi-R_sphere.surf.gii \
      --midthickness tpl-fsLR_den-32k_hemi-L_midthickness.surf.gii tpl-fsLR_den-32k_hemi-R_midthickness.surf.gii \
      --out results/gradients/vertex_mapping.csv
"""
import argparse
from pathlib import Path

from cortexgradient.vertices import select_vertices


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cifti', nargs='+', required=True, type=Path)
    ap.add_argument('--atlas', required=True, type=Path)
    ap.add_argument('--sphere', nargs=2, required=True, type=Path, metavar=('LEFT', 'RIGHT'))
    ap.add_argument('--midthickness', nargs=2, required=True, type=Path, metavar=('LEFT', 'RIGHT'))
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    mapping = select_vertices(args.cifti, args.atlas, dict(zip('LR', args.sphere)), dict(zip('LR', args.midthickness)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    mapping.to_csv(args.out, index=False)
    print(len(mapping), 'vertices;', mapping.network.value_counts().to_dict())


if __name__ == '__main__':
    main()
