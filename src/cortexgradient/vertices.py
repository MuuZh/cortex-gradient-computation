"""Common vertex support of a dataset and farthest-point down-sampling on the fs_LR 32k sphere.

For each hemisphere the candidate vertices are those present in the CIFTI files of every scan of the dataset and
finite with nonzero variance in every scan. From them, 5000 vertices are chosen by farthest-point sampling of the
spherical chord distance, starting from the lowest vertex ID; the chosen IDs are sorted. Each vertex gets the
Schaefer-400 7-network label of the atlas (or 'unlabelled').
"""
import numpy as np
import pandas as pd
import nibabel as nib

NETWORKS = ['Vis', 'SomMot', 'DorsAttn', 'SalVentAttn', 'Limbic', 'Cont', 'Default']


def farthest(x, n):
    """Indices of n points chosen by farthest-point sampling of unit vectors x (start at index 0)."""
    x = x / np.linalg.norm(x, axis=1)[:, None]
    selected = np.empty(n, int)
    dist = np.full(len(x), np.inf)
    idx = 0
    for i in range(n):
        selected[i] = idx
        dist = np.minimum(dist, np.sum((x - x[idx]) ** 2, axis=1))
        dist[selected[:i + 1]] = -1
        idx = int(np.argmax(dist))
    return selected


def cifti_hemispheres(image):
    """{'L'|'R': dict(start, stop, vertices)} for the two cortical surface models of a CIFTI dense time series."""
    out = {}
    for name, sl, bm in image.header.get_axis(1).iter_structures():
        if name in ('CIFTI_STRUCTURE_CORTEX_LEFT', 'CIFTI_STRUCTURE_CORTEX_RIGHT'):
            out['L' if name.endswith('LEFT') else 'R'] = dict(start=sl.start, stop=sl.stop, vertices=np.asarray(bm.vertex))
    return out


def atlas_networks(atlas_path):
    """{'L'|'R': {vertex: network}} from a Schaefer 7-network dlabel file (label names like 7Networks_LH_Vis_1)."""
    atlas = nib.load(str(atlas_path))
    labs = np.asarray(atlas.dataobj).ravel()
    lut = atlas.header.get_axis(0).label[0]
    net = {}
    for name, sl, bm in atlas.header.get_axis(1).iter_structures():
        if 'CORTEX' in name:
            net['L' if name.endswith('LEFT') else 'R'] = {int(v): lut[int(l)][0].split('_')[2] if int(l) > 0 else 'unlabelled'
                                                          for v, l in zip(bm.vertex, labs[sl])}
    return net


def select_vertices(cifti_paths, atlas_path, spheres, midthickness, n_per_hemisphere=5000):
    """Vertex mapping (DataFrame) for one dataset.

    cifti_paths: all scans of the dataset; spheres / midthickness: {'L': path, 'R': path} fs_LR 32k surfaces.
    Columns: index (row in the 10,000-vertex matrices; left first), hemisphere, source_vertex_id, network,
    x, y, z (midthickness), sphere_x, sphere_y, sphere_z.
    """
    net = atlas_networks(atlas_path)
    common, valid = None, {h: set(range(32492)) for h in ['L', 'R']}
    for path in cifti_paths:
        image = nib.load(str(path))
        hemis = cifti_hemispheres(image)
        if common is None:
            common = {h: set(hemis[h]['vertices'].tolist()) for h in ['L', 'R']}
        for h in ['L', 'R']:
            m = hemis[h]
            v = m['vertices']
            common[h] &= set(v.tolist())
            x = np.asarray(image.dataobj[:, m['start']:m['stop']], dtype=np.float64)
            finite = np.isfinite(x).all(axis=0)
            sd = np.std(x, axis=0)
            valid[h] &= set(v[finite & (sd > 0)].tolist())
    rows = []
    for h in ['L', 'R']:
        sphere = nib.load(str(spheres[h])).darrays[0].data.astype(float)
        mid = nib.load(str(midthickness[h])).darrays[0].data.astype(float)
        candidates = np.array(sorted(common[h] & valid[h]))
        assert len(candidates) >= n_per_hemisphere
        idx = farthest(sphere[candidates], n_per_hemisphere)
        v = np.sort(candidates[idx])
        for i, vertex in enumerate(v):
            rows.append(dict(index=i + (0 if h == 'L' else n_per_hemisphere), hemisphere=h, source_vertex_id=int(vertex),
                             network=net[h].get(int(vertex), 'unlabelled'), x=mid[vertex, 0], y=mid[vertex, 1],
                             z=mid[vertex, 2], sphere_x=sphere[vertex, 0], sphere_y=sphere[vertex, 1],
                             sphere_z=sphere[vertex, 2]))
    return pd.DataFrame(rows)


def scan_matrix(cifti_path, mapping, start=0, stop=None):
    """Time series (frames, vertices) of the mapped vertices, left then right, in mapping order."""
    image = nib.load(str(cifti_path))
    hemis = cifti_hemispheres(image)
    stop = image.shape[0] if stop is None else stop
    parts = []
    for h in ['L', 'R']:
        m = hemis[h]
        want = mapping[mapping.hemisphere == h].source_vertex_id.to_numpy()
        pos = {v: i for i, v in enumerate(m['vertices'].tolist())}
        indices = np.array([pos[v] for v in want])
        x = np.asarray(image.dataobj[start:stop, m['start']:m['stop']], dtype=float)
        parts.append(x[:, indices])
    return np.concatenate(parts, axis=1)
