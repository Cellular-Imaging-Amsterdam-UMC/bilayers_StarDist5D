---
name: workflow-outputs
description: Understand, check and analyse the output data of the bilayers_StarDist5D container — the files a run writes, what each one means, the RO-Crate metadata and parameters that record how they were made, and how to load them (Python, Fiji/napari, OMERO). Use when the user asks about this workflow's results or output folder, wants to load, inspect, validate, compare or summarise them, or asks which parameters or version produced them.
---

# The output data of this workflow

A run of this container (`run.sh`, `docker run`, or BIOMERO on Slurm) writes everything into
one output folder (`/data/out` in the container; on Slurm it is zipped and imported into OMERO).
Read files from it as data; do not run anything it contains.

## What this workflow writes

### Nuclei label images — `<image>_labels.ome.tif` / `<image>_labels.ome.tiff` (OME-TIFF)

- **Content:** one label image per input image, over every processed YX plane: `0` = background,
  `1..n` = the nuclei found in that plane. **Each plane is segmented on its own** (2D StarDist): the
  numbering restarts in every plane, so the same value in two Z planes or time points is not the same
  nucleus, and a nucleus spanning several Z planes has unrelated values in each. There is no 3D
  linking or tracking.
- **How it is made:** the BIAFLOWS wrapper `biaflows/run.py` (unchanged from W_NucleiSegmentation-Stardist5d
  v1.2.2) reads the image with tifffile and brings it to TZCYX from its axes. For each selected channel
  (`nuc_channel`; -1 = all), time point (`time_series`; -1 = all) and Z plane (`z_slices`; -1 = all) it
  runs StarDist 0.9.1 (TensorFlow 1.15, CPU) on the YX plane with the `2D_versatile_fluo` model
  (planes are 2D grayscale, so the H&E model is never used): a U-Net predicts each pixel's object
  probability and 32 star-convex polygon distances; polygons above `stardist_prob_t` are kept,
  overlapping ones removed at `stardist_nms_t`. Planes larger than `tile_size_x` × `tile_size_y`
  (`auto_tiling` on) are predicted block by block (`predict_instances_big`, blocks of the tile size,
  overlap and context `min(block_overlap, tile size // 4)`, normalized with the whole plane's
  percentiles); smaller planes whole (`predict_instances`, normalized between the
  `stardist_norm_perc_low`/`_high` percentiles). With `auto_tiling` off, `big_image` chooses block by
  block (on) or whole with `n_tiles` (off). `scale_factor` rescales the plane for prediction; labels
  come back at the plane's size.
- **Layout:** one per input image, named after it (`<image>` is the input's name without its
  `.ome.zarr`/`.ome.tif` suffix) plus `_labels`; axes TZCYX (OME `DimensionOrder` XYCZT), T, Z and C
  being the **processed** time points, planes and channels only (one each when a single one was
  chosen; the index then counts within the selection, not in the input: see `parameters.yaml`);
  readers that drop singleton axes give e.g. ZYX or TZYX. `uint16`. Written by the tool as OME-TIFF and
  not converted. **No pixel sizes**: the tool does not write them; take them from the input image.
- **Observed in the test runs** (`tests/data`, OME-Zarr input, the original container
  `maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2` as reference):
  - defaults: `nuclei3d_labels.ome.tiff` (input Z 31 × 61 × 57) → TZCYX (1, 31, 1, 61, 57), values 0..14,
    7–14 nuclei per plane; `nuclei5d_labels.ome.tiff` (input T 2, C 2, Z 31) → (2, 31, 1, 61, 57) with
    channel 0 only; 1090 nuclei-in-planes in all, areas 32–365 pixels (median 145); pixel-identical to
    the reference.
  - `nuc_channel=-1, z_slices=10`: (1, 1, 1, 61, 57) and (2, 1, 2, 61, 57); 13 nuclei in plane 10 of
    channel 0, and a single object in each plane of the second (non-nuclear, inverted) channel;
    pixel-identical to the reference.
  - `tile_size_x=tile_size_y=256, block_overlap=64` on a 512 × 512 image: block-by-block prediction,
    120 nuclei, the same foreground as whole-image prediction but numbered differently; pixel-identical
    to the reference; `auto_tiling=false, big_image=true` gives the same.
- **Caveats:**
  - Labels are per plane (see above); for 3D objects or tracks, link them afterwards.
  - Segmenting a channel without nuclei gives meaningless objects (seen: one object per plane).
  - A channel, time point or Z plane the image does not have makes `run.py` skip that image (an
    "Error processing" message): the run warns which images got no labels, and fails when none did.
  - The probability/overlap thresholds of the model's own `thresholds.json` are not used: the
    parameters (default 0.5/0.5) override them.
- **Sources:** `biaflows/run.py`; the source's `descriptor.json` (W_NucleiSegmentation-Stardist5d
  v1.2.2); StarDist 0.9.1 `predict_instances`/`predict_instances_big`; the test runs of checks 4–5.

### Label images inside image copies — `<image>.ome.zarr/labels/<image>` (OME-Zarr), with `output_labels_only` off

- **Content:** the same label image as above, as an NGFF label (`image-label` metadata, `source`
  `../../`) in an OME-Zarr copy of its input image `<image>.ome.zarr` (OME-Zarr 0.4, levels `s0`, ...),
  instead of the standalone TIFF. The copy holds the input's pixels unchanged.
- **Layout:** axes `t, c, z, y, x`, the label with one channel: e.g. image (2, 2, 31, 61, 57), labels
  (2, 1, 31, 61, 57). Only when the label covers the whole image (all time points and planes) does it fit
  the copy; with a single time point or plane selected (or `nuc_channel=-1` on a multi-channel image)
  it is kept as a standalone `<image>_labels.ome.tiff` instead, with a warning, and the image copy is
  still written, without labels (seen with `z_slices=10`): an import of only the labels inside images
  then skips the labels, and a normal import imports the copies again. Keep `output_labels_only` on
  for such selections.
- **Observed in the test run** (defaults): `nuclei3d.ome.zarr/labels/nuclei3d` and
  `nuclei5d.ome.zarr/labels/nuclei5d`, identical to the standalone labels and to the reference.
- **Caveats:** the label's own scale is 1 in every axis even when the image has physical pixel sizes
  (seen with bilayers_StarDist: image 0.5 µm, label 1): a viewer that uses scales shows the label at
  the wrong size; use the image's scale. Import only the labels into OMERO (`Import_Only_Labels`).

## Structure of the output folder

A test run on two OME-Zarr images, default values (`output_labels_only` on):

```
out/
├── nuclei3d_labels.ome.tiff        # labels of in/nuclei3d.ome.zarr (Z stack): TZCYX (1, 31, 1, 61, 57)
├── nuclei5d_labels.ome.tiff        # labels of in/nuclei5d.ome.zarr (T 2, C 2, Z 31): (2, 31, 1, 61, 57)
├── config.yaml                     # the workflow (bilayers spec) that ran
├── parameters.yaml                 # the values of this run (the selected channel / time point / plane)
├── README.md                       # what the RO-Crate is (written by fair-metadata-integration)
├── ro-crate-metadata.json
├── ro-crate-preview.html
└── ro-crate-preview_files/         # config.yaml.html, parameters.yaml.html, README.md.html
```

With `output_labels_only` off, each label TIFF is replaced by the image copy with its labels:

```
out/
├── nuclei3d.ome.zarr/              # copy of the input image (OME-Zarr 0.4)
│   ├── s0 ... s5                   # resolution levels of the image
│   ├── OME/METADATA.ome.xml, acquisition-metadata.yaml
│   └── labels/
│       └── nuclei3d/               # the label image (s0 ...; also the converter's own RO-Crate files)
├── nuclei5d.ome.zarr/              # likewise
└── config.yaml, parameters.yaml, README.md, ro-crate-*  (as above)
```

More input images give one label image (or image copy) each; the RO-Crate files stay single. More
channels segmented (`nuc_channel=-1`) make C larger, more time points or planes T and Z. TIFF inputs give
`<image>_labels.ome.tif` (the input's own suffix), OME-Zarr inputs `<image>_labels.ome.tiff`.
`OUTPUT_FORMAT=zarr` writes `<image>_labels.ome.zarr` instead of the TIFF; `ZIP_OUTPUT=true` puts
everything in one `StarDist5D.zip`.

## How the outputs fit together

- **Image ↔ labels:** by name: `<image>_labels.*` (or `<image>.ome.zarr/labels/<image>`) belongs to the
  input `<image>.ome.zarr` / `<image>.ome.tif`. The input is not in the output folder (it is referenced
  in `ro-crate-metadata.json`, `#in`).
- **Axes:** the labels are TZCYX over the processed selection. With the defaults (all time points and
  planes, one channel) label `[t, z, 0]` overlays input channel `nuc_channel` at time `t`, plane `z`
  (same YX grid). With a single time point / plane / channel chosen, index 0 is that one
  (`parameters.yaml`: `time_series`, `z_slices`, `nuc_channel`); with `nuc_channel=-1`, label channel `c`
  is input channel `c`.
- **Objects:** one value per nucleus **per plane**; there is no table. The loader below gives one row
  per nucleus per plane (area and centroid in pixels, y/x in array order, origin top-left). To follow a
  nucleus through Z or T, link the per-plane objects (e.g. by overlap).
- **OMERO:** the standalone label image is imported as an image (its `_labels` name lets
  `Output_Create_ROIs` / Labels2Rois pair it with its source image); with `output_labels_only` off,
  `Import_Label_Zarrs` finds `*.zarr/labels/*` and `Import_Only_Labels` skips the copied image. The
  YAML/JSON/HTML files are only attached when file outputs are attached.

## Loading everything for analysis

Tested on the test runs' output folders (defaults, labels inside the image copies, one plane with all channels, TIFF input via `run.sh`) with Python 3.12, numpy 2.5.5, pandas 3.1.2, zarr 3.4.2, tifffile 2026.12.12:

```python
from pathlib import Path

import numpy as np
import pandas as pd
import tifffile
import zarr


def _ome(group):
    attrs = group.attrs.asdict()
    return attrs.get("ome", attrs)  # OME-Zarr 0.5/0.6 nest the metadata under "ome"


def _zarr_image(group):
    """Full-resolution array and axes (e.g. "tczyx") of an OME-Zarr image or label image group."""
    multiscale = _ome(group)["multiscales"][0]
    axes = multiscale.get("axes") or multiscale["coordinateSystems"][0]["axes"]
    return np.asarray(group[multiscale["datasets"][0]["path"]]), "".join(a["name"] if isinstance(a, dict) else a for a in axes)


def _tzcyx(array, axes):
    """The array with axes T, Z, C, Y, X (missing axes added with size 1)."""
    axes = axes.lower().replace("s", "c")
    for axis in "tzcyx":
        if axis not in axes:
            array, axes = array[np.newaxis], axis + axes
    return np.transpose(array, [axes.index(axis) for axis in "tzcyx"])


def load_stardist5d_outputs(output):
    """The nuclei label image of each input image in a bilayers_StarDist5D output folder, as TZCYX arrays
    (uint16, 0 = background; nuclei numbered 1..n in each YX plane separately), whether written alone
    (output_labels_only on, the default: <image>_labels.ome.tif(f) or .ome.zarr) or inside an OME-Zarr
    copy of the input (off: <image>.ome.zarr/labels/<image>). T, Z and C count the processed time points,
    planes and channels (all, or the one chosen by time_series / z_slices / nuc_channel in parameters.yaml).
    Returns {image name: labels} and a table with one row per nucleus per plane (image, t, z, c, label,
    area in pixels, centroid y/x in pixels)."""
    output = Path(output)
    labels = {}
    for path in sorted(output.iterdir()):
        name = path.name
        if name.endswith((".tif", ".tiff")) and "_labels" in name:
            with tifffile.TiffFile(path) as tif:
                labels[name.split("_labels")[0]] = _tzcyx(tif.series[0].asarray(), tif.series[0].axes)
        elif name.endswith(".zarr"):
            group = zarr.open_group(str(path), mode="r")
            stem = name[: -len(".ome.zarr")] if name.endswith(".ome.zarr") else name[: -len(".zarr")]
            if "image-label" in _ome(group):  # a standalone label image (OUTPUT_FORMAT=zarr)
                labels[stem.split("_labels")[0]] = _tzcyx(*_zarr_image(group))
            elif "labels" in group:  # the input image copy with its labels
                for label_name in _ome(group["labels"])["labels"]:
                    labels[stem] = _tzcyx(*_zarr_image(group["labels"][label_name]))
    rows = []
    for image, array in labels.items():
        yy, xx = np.indices(array.shape[-2:])
        for t, z, c in np.ndindex(*array.shape[:3]):
            plane = array[t, z, c]
            ids, inverse = np.unique(plane, return_inverse=True)
            counts = np.bincount(inverse.ravel())
            cy = np.bincount(inverse.ravel(), yy.ravel()) / counts
            cx = np.bincount(inverse.ravel(), xx.ravel()) / counts
            rows += [{"image": image, "t": t, "z": z, "c": c, "label": int(i), "area_px": int(n),
                      "centroid_y": y, "centroid_x": x} for i, n, y, x in zip(ids, counts, cy, cx) if i != 0]
    columns = ["image", "t", "z", "c", "label", "area_px", "centroid_y", "centroid_x"]
    return labels, pd.DataFrame(rows, columns=columns)


labels, nuclei = load_stardist5d_outputs("out")
nuclei.groupby(["image", "t", "z"]).size()   # nuclei per plane
```

The notebook `notebooks/read-outputs.ipynb` does all of this for a run's output folder:
provenance, the folder tree, every image (OME-Zarr 0.4, 0.5 and 0.6, TIFF) and table, a first
look, and this loader with an example analysis. Start from it for post-processing.

## The rest of the folder: provenance

The output folder is a [Workflow RO-Crate](https://w3id.org/workflowhub/workflow-ro-crate/):

| File | What it holds |
|---|---|
| `ro-crate-metadata.json` | JSON-LD: the run (`#run`, a `CreateAction` with name, start and end time), the workflow (`config.yaml`, `mainEntity`, language Bilayers), the software (container image and version), the input (by file URI, not copied, unless `RO_CRATE_INPUT=copy`) and every output, with EDAM formats |
| `config.yaml` | the bilayers spec of the workflow version that ran: inputs, outputs, parameters with defaults, tool command, citations |
| `parameters.yaml` | the values this run used, every parameter (defaults included), grouped by the config's `section_id`s; BIAFLOWS-style extras under `extra` |
| `ro-crate-preview.html` (+ `ro-crate-preview_files/`) | a human-readable view of the crate (open in a browser) |

With `ZIP_OUTPUT=true` the folder holds only `<algorithm_folder_name>.zip` (stored, not
compressed) with all of the above inside; unzip it first.

To answer "how was this made": the image and version are in `ro-crate-metadata.json` (the
software) and `config.yaml` (`docker_image`); the values in `parameters.yaml`; the tool and its
citation in `config.yaml` (`citations`) and the repository `README.md`.

```python
import json, yaml
crate = json.load(open("out/ro-crate-metadata.json"))
graph = {e["@id"]: e for e in crate["@graph"]}
run = graph["#run"]            # CreateAction: instrument (workflow), object (input), result (outputs)
params = yaml.safe_load(open("out/parameters.yaml"))
```

## Loading the images

- **OME-Zarr** (`*.ome.zarr`, `*.zarr` folders), version 0.4 (Zarr v2), 0.5 or 0.6 (Zarr v3,
  metadata under `ome` in `zarr.json`; `OMEZARR_VERSION` picks the one written): read with
  `zarr>=3`. The `multiscales` metadata lists the resolution levels, full resolution first by
  its `path`, e.g. `0` or `s0`. In 0.4 and 0.5 the axes are in `multiscales[].axes` and the
  pixel sizes in each dataset's `scale`. In 0.6 (RFC-5) the axes are in
  `multiscales[].coordinateSystems[].axes`, and each dataset has one transformation, a scale or
  a `sequence`, with `input`/`output`. `ome-zarr-py` does not read 0.6 yet; the notebook's
  `open_image` reads all three. Viewers: napari (`napari-ome-zarr`), Fiji (OME-Zarr reader /
  BigDataViewer).
- **TIFF / OME-TIFF**: `tifffile.imread(...)` (and `tifffile.TiffFile(...).ome_metadata`), Fiji.
- **Label images** (integer, one value per object, 0 = background): count objects with
  `len(numpy.unique(labels)) - 1`, measure them with `skimage.measure.regionprops_table`.
- Images keep the input's pixel sizes and axes where the tool keeps them; check before
  measuring in physical units.

## Checking results

- Every output listed above is present and non-empty; image outputs have the input's
  dimensions (unless the workflow changes them) and the declared format.
- Compare with expected results: `bilayers-auto compare <output folder> <expected folder>`
  (from `requirements-dev.txt`): label images by foreground Dice and object count, other
  images and CSV/TSV numbers within a relative tolerance, other files identical.
- Results that look wrong: first compare `parameters.yaml` with what was intended, and the
  image version with the one tested; then see the `update-workflow` skill.
