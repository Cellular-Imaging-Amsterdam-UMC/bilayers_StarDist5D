# bilayers_StarDist5D

> 🧩 **Standalone tool, also integrated in <img src="https://raw.githubusercontent.com/NL-BioImaging/OMERO.biomero/refs/tags/v1.2.1/webapp/src/img/biomero-logo.svg" alt="BIOMERO" height="16" style="height:16px; width:auto; vertical-align:middle;"> BIOMERO 2.0** — Use it on its own (see below), or as part of a complete FAIR infrastructure: see the [**NL-BIOMERO Documentation**](https://nl-bioimaging.github.io/NL-BIOMERO/) 📖

> This bilayers workflow container was generated with AI assistance (Claude Code, using the
> `create-bilayers-container` skill) using
> [bilayers-auto-container](https://github.com/NL-BioImaging/bilayers-auto-container) from
> [W_NucleiSegmentation-Stardist5d](https://github.com/maartenpaul/W_NucleiSegmentation-Stardist5d) (v1.2.2). It runs on Slurm,
> is described by a [bilayers](https://github.com/bilayer-containers/bilayers) spec
> (`config.yaml`), and adds OME-Zarr conversion and RO-Crate metadata. See
> [generated-notes.md](generated-notes.md) for how it was made.

Nuclei segmentation of 5D images (T, Z, C, Y, X) with [StarDist](https://github.com/stardist/stardist)
0.9.1 (TensorFlow 1.15, CPU) and its pre-trained 2D `2D_versatile_fluo` model, applied to every
selected Z plane, time point and channel, with block-by-block prediction for large planes; as in the
BIAFLOWS workflow
[W_NucleiSegmentation-Stardist5d](https://github.com/maartenpaul/W_NucleiSegmentation-Stardist5d) v1.2.2,
whose wrapper (`biaflows/run.py`) runs unchanged. The result is one label image per input image, with
the nuclei numbered **per plane** (2D segmentation, no 3D linking).

For plain 2D images (including RGB H&E), see
[bilayers_StarDist](https://github.com/Cellular-Imaging-Amsterdam-UMC/bilayers_StarDist).

## Credit

- **StarDist**: Uwe Schmidt, Martin Weigert, Coleman Broaddus and Gene Myers, *Cell Detection with
  Star-convex Polygons*, MICCAI 2018, [doi:10.1007/978-3-030-00934-2_30](https://doi.org/10.1007/978-3-030-00934-2_30).
  BSD-3-Clause. The pre-trained models are those shipped with the BIAFLOWS workflow (`models/`).
- **BIAFLOWS workflow** W_NucleiSegmentation-Stardist5d by Maarten Paul, after NEUBIAS WG5's
  W_NucleiSegmentation-Stardist, Apache-2.0; BIAFLOWS: Ulysse Rubens et al., *BIAFLOWS: A Collaborative
  Framework to Reproducibly Deploy and Benchmark Bioimage Analysis Workflows*, Patterns 2020,
  [doi:10.1016/j.patter.2020.100040](https://doi.org/10.1016/j.patter.2020.100040).
- This repository is Apache-2.0 ([LICENSE](LICENSE), from the BIAFLOWS workflow). Test data: see
  [tests/data/README.md](tests/data/README.md).

## Inputs, parameters and outputs

- **Input**: a folder of images, one image per file or OME-Zarr store, with up to 5 dimensions: OME-Zarr
  or TIFF, as the Slurm client delivers them. The tool reads TIFF (with its axes), so OME-Zarr is
  converted to OME-TIFF for it.
- **Output**: one `uint16` OME-TIFF label image per input image, `<image>_labels.ome.tif(f)`, axes TZCYX
  over the processed time points, planes and channels (0 = background, 1..n = the nuclei of each
  plane), plus the RO-Crate metadata (below). With `output_labels_only` off, the labels are written into
  an OME-Zarr copy of the input image instead (`<image>.ome.zarr/labels/<image>`), when they cover the
  whole image. The `workflow-outputs` skill (`.claude/skills/workflow-outputs/SKILL.md`) and
  `notebooks/read-outputs.ipynb` describe and load the outputs.
- If an image has no channel, time point or plane with the chosen index, it is skipped with a message;
  the run warns which images got no labels and fails when none did.

## Run it yourself

### Get the image

```
docker pull cellularimagingcf/bilayers_stardist5d:v1.0.0
```

(published by the Release workflow, see below), or build it:

```
docker build -t cellularimagingcf/bilayers_stardist5d:v1.0.0 .
```

(`run.sh` runs the image named in `config.yaml`, `docker_image`.)

### With the script

```
./run.sh <input folder> <output folder> [--<param>=<value> ...]
./run.sh images/ results/ --nuc_channel=1 --stardist_prob_t=0.6
```

`RUNTIME=podman|apptainer|singularity` picks another engine, `IMAGE=...` another image (or a `.sif`
file with Apptainer). On Windows, run it from Git Bash. `./run.sh --help` lists these.

### Without the script

```
docker run --rm -v <in>:/data/in -v <out>:/data/out cellularimagingcf/bilayers_stardist5d:v1.0.0 \
    --infolder=/data/in --outfolder=/data/out --nuc_channel=1
apptainer run --bind <in>:/data/in,<out>:/data/out docker://cellularimagingcf/bilayers_stardist5d:v1.0.0 \
    --infolder=/data/in --outfolder=/data/out --nuc_channel=1
```

Podman takes the same arguments as Docker (add `:Z` to the volumes on SELinux hosts).

### Parameters

| Flag | Type | Default | Meaning |
|---|---|---|---|
| `--stardist_prob_t` | float | 0.5 | Object probability threshold in [0, 1]: higher gives fewer nuclei, but fewer false positives |
| `--stardist_nms_t` | float | 0.5 | Overlap threshold of the non-maximum suppression in [0, 1]: higher lets nuclei overlap more |
| `--stardist_norm_perc_low` | float | 1.0 | Lower intensity percentile of each plane mapped to 0 before prediction |
| `--stardist_norm_perc_high` | float | 99.8 | Upper intensity percentile of each plane mapped to 1 before prediction |
| `--nuc_channel` | integer | 0 | Channel to segment (from 0), or -1 for every channel |
| `--time_series` | integer | -1 | Time point to process (from 0), or -1 for all |
| `--z_slices` | integer | -1 | Z plane to process (from 0), or -1 for all |
| `--scale_factor` | float | 1.0 | Scale planes for prediction: below 1 for large nuclei, above 1 for small ones |
| `--tile_size_x` | integer | 1024 | Tile width: larger planes are predicted block by block |
| `--tile_size_y` | integer | 1024 | Tile height |
| `--block_overlap` | integer | 128 | Overlap and context between blocks (at most a quarter of the smaller tile size) |
| `--auto_tiling` | checkbox | True | Predict block by block only planes larger than the tile size; off: `--big_image` decides |
| `--big_image` | checkbox | False | Only with auto tiling off: every plane block by block (True) or whole, in tiles (False) |
| `--output_labels_only` | checkbox | True | Write only the label images (True), or each inside an OME-Zarr copy of its input image (False) |

Parameters left out take their defaults. Or put them all in a file, `--params params.yaml`:

```yaml
nuc_channel: 1
time_series: -1
z_slices: -1
stardist_prob_t: 0.6
stardist_nms_t: 0.5
tile_size_x: 1024
tile_size_y: 1024
output_labels_only: true
```

To run again with an earlier run's values, give its `parameters.yaml` (every output folder has one):
`./run.sh images/ more-results/ --params results/parameters.yaml`. Arguments on the command line still
win, e.g. to change one value, and the output folder is the new run's. With `docker run`, mount the
earlier output folder and give it as `--params` (template v0.3.0).

(`./run.sh images/ results/ --params params.yaml`).

### Inputs and outputs

The input folder holds one image per file (`.tif`, `.ome.tif`) or OME-Zarr store (`.zarr`,
`.ome.zarr`). The output folder gets:

- `<image>_labels.ome.tif(f)`: the nuclei labels of each input image, TZCYX OME-TIFF as the tool writes
  them (not converted); or, with `--output_labels_only=False`, `<image>.ome.zarr` with the labels in
  `labels/` (keep it on when you select a single time point, plane or several channels: such labels do
  not fit the image copy and stay standalone, and that image copy is not written);
- the RO-Crate: `ro-crate-metadata.json` (the run, the workflow, the image and its version, the input
  and every output), `config.yaml` (this workflow), `parameters.yaml` (the values used), `README.md`
  and `ro-crate-preview.html`.

The input images are referenced in the RO-Crate, not copied.

### Settings

Environment overrides (see the template's
[container contract](https://github.com/NL-BioImaging/bilayers-auto-container/blob/v0.3.0/.claude/skills/create-bilayers-container/references/container-contract.md)):
`OUTPUT_FORMAT` (`auto`, default: labels stay TIFF; `zarr`: OME-Zarr labels), `ZIP_OUTPUT=true` (one
uncompressed `StarDist5D.zip`), `RO_CRATE=false`, `RO_CRATE_INPUT=copy`, `CONVERT_INPUTS`,
`OMEZARR_VERSION`. Set them for `run.sh` (`ZIP_OUTPUT=true ./run.sh ...`), or pass them with
`-e NAME=value` (Docker/Podman) or `--env NAME=value` (Apptainer).

## On Slurm (BIOMERO)

BIOMERO reads `config.yaml` at a release tag and runs the image (converted to Singularity) with
`--infolder=<job>/data/in --outfolder=<job>/data/out` and the parameters. It runs on CPU; time grows
with the number of planes (T × Z × channels): the 2 × 31-plane test image takes about 15 s.

## Releasing

Run the **Release** workflow (Actions > Release, or `gh workflow run release.yml -f version=vX.Y.Z`);
it sets `docker_image.tag`, tests, builds and publishes `cellularimagingcf/bilayers_stardist5d:vX.Y.Z`
to Docker Hub (needs the repository secrets `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN` or
`REGISTRY_USERNAME`/`REGISTRY_TOKEN`), then tags and creates the GitHub release. See the
`release-workflow` skill (`.claude/skills/release-workflow/SKILL.md`).

## Development

```
pip install -r requirements-dev.txt
bilayers-auto validate config.yaml --slurm
pytest -m "not container"      # config, Slurm arguments, BIAFLOWS call, Dockerfile
pytest -m container            # builds the image and runs it on tests/data (needs Docker)
```

See the `update-workflow` skill (`.claude/skills/update-workflow/SKILL.md`) and
[generated-notes.md](generated-notes.md).
