# Generated notes

This repository was created with AI assistance (Claude Code, using the `create-bilayers-container`
skill of [bilayers-auto-container](https://github.com/NL-BioImaging/bilayers-auto-container), template
tag **v0.2.0**) from the BIAFLOWS workflow
[maartenpaul/W_NucleiSegmentation-Stardist5d](https://github.com/maartenpaul/W_NucleiSegmentation-Stardist5d)
at tag **v1.2.2** (commit `f093860`): a BIAFLOWS `descriptor.json` (cytomine-0.1) and a `BiaflowsJob`
wrapper (`run.py`) applying StarDist 0.9.1 (tf1) 2D models to every Z plane, time point and channel of
5D images, with tiling, in a `python:3.7-bullseye` image. It follows the skill's procedure; every file
was written from the skill, its references and the template's own files. Refs NL-BioImaging/biomero-workflows#3.

No human review has been recorded yet.

## Tasks performed

| Change | What it does |
|---|---|
| `config.yaml` (new) | Bilayers spec drafted with `bilayers-auto from-biaflows` from the source's `descriptor.json` (re-dumped as JSON first: the drafter parses JSON as YAML). Input `infolder` (`--infolder`, `format: [tiff]`, `depth`/`timepoints` true), output `outfolder` (`--outfolder`, `format: [tiff]`, `subtype: [label]`, `depth`/`timepoints` true), the source's twelve parameters with its ids and defaults (integers for channel/time/plane/tile values, which `run.py` checks with `isinstance(..., int)`), sections `stardist`/`dimensions`/`tiling`; **`big_image` added**: `run.py` reads it when `auto_tiling` is off, but the source's descriptor does not declare it, so `auto_tiling=false` failed for every image in the original; the reserved `output_labels_only` parameter; citations (StarDist, BSD-3-Clause; BIAFLOWS, Apache-2.0); `docker_image` `cellularimagingcf/bilayers_stardist5d:v1.0.0`. |
| `descriptor.json`, `.github/workflows/docker-image.yml` (not copied) | Left out: the Slurm client reads `config.yaml`; the source's Docker Hub workflow is replaced by the template's Release workflow. BiaflowsJob still needs a descriptor in local mode: `wrapper.py` writes one from `config.yaml` at run time. |
| `wrapper.py` | The template's entrypoint with a tool hook around `biaflows_tool`: writes the descriptor (`descriptor_from_bilayers`, without the reserved `output_labels_only`), sets `HOME` to the staging folder (BIAFLOWS' `prepare_data` creates `$HOME/standalone/tmp`), runs `python /app/biaflows/run.py --descriptor <file> --infolder --outfolder --gtfolder --local -nmc --<id> <value>`, and then checks the outputs: `run.py` catches each image's error and goes on, so the hook warns which images got no labels and fails when none did (otherwise the run would succeed with only the RO-Crate). |
| `biaflows/run.py`, `models/`, `LICENSE` | The source's wrapper, its two pre-trained models and its Apache-2.0 licence, unchanged. |
| `Dockerfile` | The template's Dockerfile on the source's base `python:3.7-bullseye` (pinned by digest). Debian packages from the base image's own snapshot (snapshot.debian.org, 2023-09-19): bullseye's mirrors are past support and were inconsistent (404s). Tool layer: `libgeos-dev`; every package at the exact version of the original image (`requirements-tool.txt`, its `pip freeze`, installed with `--no-deps`: the source's sequential installs left Pillow 9.5.0 next to the Cytomine client's `Pillow<7`, which a resolver refuses); the Cytomine client v2.7.3 and BIAFLOWS utilities v0.9.2 from their git tags (`--no-deps`); the models and `run.py`. The utilities' metric binaries are not installed (`-nmc`). Bilayers layer: uv 0.9.30 (binary from its official image, pinned; no uv release installs with pip on Python 3.7) makes `/opt/bilayers` (Python 3.12.12) with `bilayers-auto-container@v0.2.0`; entrypoint `/opt/bilayers/bin/python /app/wrapper.py`. OCI labels with the generated-with notice. |
| `requirements-tool.txt` (new) | The `pip freeze` of `maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2` (Python 3.7.17), without the two git-installed packages. The rebuilt image's freeze equals it (those two recorded as git URLs). |
| `run.sh`, `.gitattributes` | The template's `run.sh` with `--infolder`/`--outfolder`; executable, LF line endings; test data kept byte for byte. |
| `tests/test_workflow.py`, `pytest.ini`, `requirements-dev.txt` | Validation, the Slurm client's arguments and values, the BIAFLOWS call (arguments, int/boolean values, descriptor ids and types, `HOME`) with `subprocess.run` mocked, the output check, Dockerfile checks, no descriptor, the test data; `container` tests: four cases reproducing reference runs (defaults; all channels + one plane; tiled; `auto_tiling` off + `big_image`), and the labels inside the image copies with `output_labels_only=false`. |
| `tests/data/` | OME-Zarr test inputs and the expected labels from the original container (see Test data). |
| `.github/workflows/ci.yml` | Validate + `pytest -m "not container"` on Python 3.12 (pip cache on `requirements-dev.txt`). |
| `.github/workflows/release.yml`, `.claude/skills/{update,release}-workflow/` | Copied verbatim from the template's `workflow-files/`; `PUBLISH: "true"` (Docker Hub, `cellularimagingcf`). |
| `.claude/skills/workflow-outputs/SKILL.md` | What the outputs hold (per-plane labels, TZCYX over the selection), the output folder, how they relate, and a loader tested on the test runs' output folders. |
| `notebooks/read-outputs.ipynb` | The template's notebook with this workflow's loader and an analysis (nuclei per plane, label planes); executed on three test output folders, committed without outputs. |
| `README.md`, `.gitignore`, `.dockerignore` | Description, credit, parameters, *Run it yourself*, Slurm, release and development notes. |

## Test data

From the source tool: the source workflow has no test data, so StarDist's own bundled example images
were used (`img3d.tif` synthetic 3D nuclei, and a TCZYX image made from it; `img2d.tif`, 2018 Data
Science Bowl, CC0; see `tests/data/README.md`), as OME-Zarr. Expected outputs: **reference runs of the
original container** `maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2` (BIAFLOWS local mode) on the
same images as OME-TIFF.

| Check | Input | Values | Result |
|---|---|---|---|
| `pytest -m container` / `container-test` | `in/` (Z stack, TCZYX) | defaults | Dice 1.000, 14/14 objects per image, pixel-identical |
| same | `in/` | `nuc_channel=-1, z_slices=10` | Dice 1.000, 13/13, pixel-identical |
| same | `in-tiled/` (512 × 512) | tiles 256, overlap 64 (block by block) | Dice 1.000, 120/120, pixel-identical |
| same | `in-tiled/` | as above + `auto_tiling=false, big_image=true` | pixel-identical to the tiled reference |
| same, `output_labels_only=false` | `in/` | defaults | labels in `<image>.ome.zarr/labels/<image>` (2-channel image, 1-channel label), identical |
| `run.sh` | TIFF | defaults | Dice 1.000, pixel-identical |
| `run.sh --params` (README example) | TIFF | `nuc_channel=1` | `nuclei5d` labelled; `nuclei3d` (one channel) skipped with a warning |
| `run.sh --nuc_channel=5` | TIFF | | fails: no labels written for any image |
| Read-only root, user 12345, `HOME=/nonexistent` (as Singularity) | OME-Zarr | defaults | ran, same outputs |

"Objects" counts distinct label values over the whole image (labels restart per plane). Tolerances:
the defaults (`--min-dice 0.9`); the results are exact. Against StarDist's synthetic 3D ground truth
(`mask3d.tif`) the per-plane 2D segmentation has a foreground Dice of 0.77 (for information).

## Verified

- `bilayers-auto validate config.yaml --slurm`; `bilayers-auto command` (bilayers-style command; the
  BIAFLOWS-style call that runs is checked by `test_biaflows_call` and seen in the container logs).
- `pytest -m "not container"` (11 tests) and `pytest -m container` (5 tests) pass.
- The container on OME-Zarr and TIFF input, laid out like a Slurm job with the Slurm client's own
  arguments, reproduces the original container exactly for the defaults, a channel/plane selection
  and block-by-block prediction; both `output_labels_only` modes; RO-Crate written; no input copy by
  default.
- Runs with a read-only image as an arbitrary user without a usable `HOME`.
- The rebuilt tool environment equals the original image's (`pip freeze`).
- The `workflow-outputs` loader and the notebook on the kept output folders.

## Still to verify

- On a real Slurm cluster with Singularity/Apptainer and with BIOMERO's import (only emulated here).
- Large images (block-by-block prediction was tested on 512 × 512 with small tiles only) and memory use.
- `scale_factor` other than 1 and `auto_tiling=false, big_image=false` (`n_tiles` path) were not
  compared with a reference.
- GPU: not used (TensorFlow 1.15 CPU, as the source).
- The image has not been published yet (needs the Docker Hub secrets, then the Release workflow).

## Known limitations (template v0.2.0)

- Labels written inside the image copy (`output_labels_only` off) get scale 1, not the image's pixel
  size; the standalone label TIFF has no pixel size either (the tool writes none).
- With `output_labels_only` off, labels that do not cover the whole image (one time point or plane, or
  several channels) stay standalone, and the image copies are still written without them.
