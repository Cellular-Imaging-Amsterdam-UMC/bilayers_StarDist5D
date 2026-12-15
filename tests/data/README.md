# Test data

Inputs, from StarDist's bundled example data (`stardist/data/images`, StarDist 0.9.1, BSD-3-Clause),
written as OME-TIFF and converted to OME-Zarr 0.4 with bilayers_auto (biomero-converter), with the
`omero` rendering block exported images have (the converter's own RO-Crate files removed):

- `in/nuclei3d.ome.zarr`: `img3d.tif`, StarDist's synthetic 3D nuclei, as a Z stack (Z 31, Y 61, X 57,
  `uint16`).
- `in/nuclei5d.ome.zarr`: a TCZYX image made from it (T 2, C 2, Z 31, Y 61, X 57): channel 0 the stack
  (time point 1 mirrored in X), channel 1 the inverted stack (a non-nuclear channel).
- `in-tiled/nuclei2d.ome.zarr`: `img2d.tif`, a 512 × 512 fluorescence image of nuclei from the 2018 Data
  Science Bowl (Caicedo et al., Nature Methods 16, 2019; BBBC038, CC0), for block-by-block prediction.

Expected outputs: the labels of the **original container** `maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2`
(`sha256:3025eff1cddac776d52e56224cd69771daf81ebeb3b4b3c1fdadfcced1c95bd9`) on the same images as
OME-TIFF, run in BIAFLOWS local mode:

```
docker run --rm -v <tiff>:/data/in -v <out>:/data/out -v <gt>:/data/gt \
    maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2 --infolder /data/in --outfolder /data/out \
    --gtfolder /data/gt --local -nmc --stardist_prob_t 0.5 --stardist_nms_t 0.5 \
    --stardist_norm_perc_low 1.0 --stardist_norm_perc_high 99.8 --scale_factor 1.0 --auto_tiling true \
    --time_series -1 <values below>
```

- `expected/`: `--nuc_channel 0 --z_slices -1 --tile_size_x 1024 --tile_size_y 1024 --block_overlap 128`
  (the defaults): `nuclei3d` (1, 31, 1, 61, 57) and `nuclei5d` (2, 31, 1, 61, 57) as TZCYX, 7–14 nuclei
  per plane;
- `expected-select/`: `--nuc_channel -1 --z_slices 10` (other values as above): one plane, all channels;
- `expected-tiled/`: `--nuc_channel 0 --z_slices -1 --tile_size_x 256 --tile_size_y 256 --block_overlap 64`
  on `in-tiled/`: block-by-block prediction, 120 nuclei.

The original container cannot run `--auto_tiling false` (its descriptor lacks `big_image`, which
`run.py` then reads); `auto_tiling=false, big_image=true` with the tiled values takes the same code path
as `expected-tiled/` and is compared with it.
