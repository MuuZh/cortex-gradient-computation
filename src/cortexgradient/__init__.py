"""Individual functional gradients of the cortex (diffusion-map embedding of each scan's own FC).

Modules
-------
numerics  Fisher-z FC, sparse cosine affinity, diffusion map, Procrustes alignment (BrainSpace translation)
vertices  common vertex support and farthest-point down-sampling on the fs_LR sphere
metrics   gradient range, gradient dispersion and network rank slope
"""

__version__ = "1.0.0"
