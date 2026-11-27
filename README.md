# cortex-gradient-computation

Individual functional gradients of the cortex, computed from each scan's own functional connectivity (FC), as used in
the psychedelic cortical spiral study. The code is a Python translation of the BrainSpace diffusion-map pipeline with
explicit numerical checks. It produces, for every scan, the scan's own gradients aligned to a dataset template and
three scan-level measures: gradient range, gradient dispersion and gradient slope.

Related repositories: [Brain-Vortex-Detection-PY](https://github.com/MuuZh/Brain-Vortex-Detection-PY) (phase and
spirals) and [psychedelic-spiral-manuscript-analysis](https://github.com/MuuZh/psychedelic-spiral-manuscript-analysis)
(measures, statistics and figures of the study, which use the outputs of this repository).

## Contents

```
src/cortexgradient/
  numerics.py   Fisher-z FC, sparse cosine affinity, diffusion map, generalized Procrustes alignment, self-test
  vertices.py   common vertex support of a dataset, farthest-point down-sampling, CIFTI vertex extraction
  metrics.py    gradient range, gradient dispersion, network rank slope
scripts/
  select_vertices.py   step 1, once per dataset
  embed_scan.py        step 2, once per scan
  align_group.py       step 3, once per dataset
```

## Installation

Python 3.11 or newer.

```bash
git clone https://github.com/MuuZh/cortex-gradient-computation.git
cd cortex-gradient-computation
pip install -r requirements.txt     # exact versions used in the study (optional)
pip install -e .
```

## Input data

* CIFTI dense time series in fs_LR 32k space (`*.dtseries.nii`) of every scan of a dataset (all participants and
  sessions).
* The Schaefer-400 7-network parcellation in fs_LR 32k space
  (`Schaefer2018_400Parcels_7Networks_order.dlabel.nii`, from the CBIG repository).
* The fs_LR 32k sphere and midthickness surfaces of both hemispheres, for example
  `tpl-fsLR_den-32k_hemi-{L,R}_{sphere,midthickness}.surf.gii` from neuromaps.

## Step 1: vertices (`scripts/select_vertices.py`, once per dataset)

```bash
python scripts/select_vertices.py --cifti data/DMT/*.dtseries.nii \
    --atlas Schaefer2018_400Parcels_7Networks_order.dlabel.nii \
    --sphere tpl-fsLR_den-32k_hemi-L_sphere.surf.gii tpl-fsLR_den-32k_hemi-R_sphere.surf.gii \
    --midthickness tpl-fsLR_den-32k_hemi-L_midthickness.surf.gii tpl-fsLR_den-32k_hemi-R_midthickness.surf.gii \
    --out results/gradients/DMT/vertex_mapping.csv
```

Per hemisphere, the candidates are the cortical vertices present in every scan of the dataset and finite with
nonzero variance in every scan. 5000 vertices are chosen by farthest-point sampling of the spherical chord distance
(starting from the lowest vertex ID), giving 10,000 vertices per dataset (left hemisphere first). Each vertex carries
its Schaefer network label. The output lists, for each row of the later matrices, the hemisphere, the fs_LR vertex
ID, the network and the coordinates. About 30 s for 40 scans.

## Step 2: each scan's own gradients (`scripts/embed_scan.py`, once per scan)

```bash
python scripts/embed_scan.py --cifti data/DMT/sub-01_drug.dtseries.nii \
    --mapping results/gradients/DMT/vertex_mapping.csv --name DMT_S01_Drug --out results/gradients/DMT/embeddings
```

1. FC: Pearson correlation of the 10,000 vertex time series, Fisher z (clipped at +-(1 - 1e-7)), zero diagonal.
2. Affinity: each row keeps its top 10% (90th percentile, Hazen definition); the affinity of two vertices is the
   cosine similarity of their sparse rows, with negative values set to zero; the graph must be connected.
3. Diffusion map (alpha = 0.5): k = floor(sqrt(10,000)) = 100 eigenpairs of the symmetrically normalized kernel
   by Lanczos iteration (tolerance 1e-9, fixed start vector; residual checked below 1e-7); right eigenvectors are
   normalized and sign-fixed; gradient i = (psi_i / psi_0) mu_i / (1 - mu_i), i = 1..10.

Outputs: `<name>_embedding.npz` (embedding, eigenvalues, diffusion_weights, right_eigenvectors) and `<name>_fc.npy`
(Fisher-z FC, 800 MB in float64; needed once by step 3 and can be deleted afterwards). About 1 minute and 6 GB of
memory per scan. The start vector is drawn from a seed derived from `--name`; any other seed gives the same result
within solver tolerance.

## Step 3: template, alignment and measures (`scripts/align_group.py`, once per dataset)

```bash
python scripts/align_group.py --scans scans_DMT.csv --embeddings results/gradients/DMT/embeddings \
    --mapping results/gradients/DMT/vertex_mapping.csv --name DMT20 --out results/gradients/DMT
```

`scans_DMT.csv` lists every scan of the dataset (columns `name`, `subject`, `condition`; condition is `Drug` or
`PCB`), with the names used in step 2.

1. Template: the mean Fisher-z FC of all scans gives a group embedding (steps 2-3 above), oriented so that the
   Default network lies above the Visual and Somatomotor networks on gradient 1.
2. Alignment: generalized Procrustes analysis of every scan's 10 gradients to the template (rotation only, no
   scaling; 10 iterations, the template becoming the mean of the aligned scans).
3. Measures per scan (all 10,000 vertices):
   * gradient range (`G1_range`): maximum minus minimum of the aligned gradient 1;
   * gradient dispersion (`G3_dispersion`): root-mean-square distance of the vertices from their centroid in the space
     of the scan's own first three diffusion coordinates at diffusion time t = 1 (psi_i / psi_0 * mu_i), which does
     not depend on the alignment;
   * gradient slope (`network_rank_slope`): least-squares slope of the network means of the aligned gradient 1 against
     the rank (1-7) of the networks on the template's gradient 1; the network means are also written (`G1_<network>`).

Outputs: `aligned/<name>.npz` (aligned gradients, rotation), `reference.npz` (initial and final template),
`network_order.csv` and `gradient_metrics.csv`. About 2 minutes for 40 scans; memory is dominated by two
10,000 x 10,000 matrices.

## Use in the study

`gradient_metrics.csv` of each dataset enters `scripts/participant_table.py` of the analysis repository (gradient
range, dispersion and slope), and the aligned gradient 1 of each scan (`aligned/<name>.npz`) is the reference map of
the cosine alignment index (`scripts/cai.py` of the analysis repository). The study used `--name DMT20` and `LSD14`
in step 3 and scan names of the form `DMT_S01_Drug` in step 2.

## License

MIT (see `LICENSE`).
