"""Checks for this workflow: the config, the arguments the Slurm client sends, the BIAFLOWS call of the
tool, the Dockerfile and (marked ``container``) the image on the test data in ``tests/data``."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile
import yaml

from bilayers_auto import BilayersSpec, RunContext
from bilayers_auto.cli import main as bilayers_auto_cli
from bilayers_auto.compare import compare_images
from bilayers_auto.container_test import container_test
from bilayers_auto.contract import slurm_argv
from bilayers_auto.labels import RESERVED_PARAMS

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.yaml"
DATA = Path(__file__).parent / "data"
# the parameters of the source's descriptor.json (W_NucleiSegmentation-Stardist5d v1.2.2), and big_image,
# which run.py reads when auto_tiling is off but the source's descriptor did not declare
SOURCE_PARAMETERS = ["stardist_prob_t", "stardist_nms_t", "stardist_norm_perc_low", "stardist_norm_perc_high",
                     "nuc_channel", "time_series", "z_slices", "scale_factor", "tile_size_x", "tile_size_y",
                     "block_overlap", "auto_tiling"]
DEFAULTS = {"stardist_prob_t": 0.5, "stardist_nms_t": 0.5, "stardist_norm_perc_low": 1.0,
            "stardist_norm_perc_high": 99.8, "nuc_channel": 0, "time_series": -1, "z_slices": -1,
            "scale_factor": 1.0, "tile_size_x": 1024, "tile_size_y": 1024, "block_overlap": 128,
            "auto_tiling": True, "big_image": False, "output_labels_only": True}

sys.path.insert(0, str(ROOT))
import wrapper  # noqa: E402


def test_config_is_valid_for_bilayers_and_slurm():
    assert bilayers_auto_cli(["validate", str(CONFIG), "--slurm"]) == 0


def test_slurm_arguments_resolve(tmp_path):
    """The arguments the Slurm client generates (defaults) give the input and output folders and the values."""
    spec = BilayersSpec(CONFIG)
    values = spec.parse_args(slurm_argv(CONFIG, tmp_path))
    assert values.inputs["infolder"] == tmp_path / "data" / "in"
    assert values.outputs["outfolder"] == tmp_path / "data" / "out"
    assert values.params == DEFAULTS
    command = spec.command(values)
    assert command[:2] == ["python", "/app/biaflows/run.py"]


def _context(tmp_path, **params):
    spec = BilayersSpec(CONFIG)
    values = spec.parse_args(slurm_argv(CONFIG, tmp_path, **params))
    # as bilayers_auto.run gives it to the tool: without the parameters it handles itself
    values.params = {name: value for name, value in values.params.items() if name not in RESERVED_PARAMS}
    work = tmp_path / "work"
    work.mkdir()
    (tmp_path / "data" / "in").mkdir(parents=True)
    (tmp_path / "staging").mkdir()
    return RunContext(spec=spec, values=values, inputs={"infolder": tmp_path / "data" / "in"},
                      outputs={"outfolder": tmp_path / "staging"}, workdir=work)


def test_biaflows_call(tmp_path, monkeypatch):
    """wrapper.py calls the unchanged BIAFLOWS wrapper BIAFLOWS style (bilayers_auto's biaflows_tool), with a
    descriptor written from the config and HOME in the work folder."""
    calls = []
    monkeypatch.setattr("subprocess.run", lambda argv, check, env=None: calls.append((argv, env)))
    ctx = _context(tmp_path, nuc_channel=1, auto_tiling=False)
    wrapper.stardist5d(ctx)
    [(argv, env)] = calls
    descriptor_file = ctx.workdir / "biaflows-descriptor.json"
    assert argv[:4] == ["python", "/app/biaflows/run.py", "--descriptor", str(descriptor_file)]
    assert argv[argv.index("--infolder") + 1] == str(tmp_path / "data" / "in")
    assert argv[argv.index("--outfolder") + 1] == str(tmp_path / "staging")
    assert "--local" in argv and "-nmc" in argv
    assert argv[argv.index("--nuc_channel") + 1] == "1"  # an int for run.py's isinstance check
    assert argv[argv.index("--auto_tiling") + 1] == "false"
    assert argv[argv.index("--big_image") + 1] == "false"
    assert "--output_labels_only" not in argv
    # BiaflowsJob types the values from the descriptor: every parameter run.py reads
    descriptor = {param["id"]: param["type"] for param in json.loads(descriptor_file.read_text())["inputs"]}
    assert list(descriptor) == [*SOURCE_PARAMETERS, "big_image"]
    assert descriptor["auto_tiling"] == descriptor["big_image"] == "Boolean"
    assert descriptor["nuc_channel"] == "Number"
    assert env["HOME"] == str(ctx.workdir / "home")


def test_no_labels_written_fails(tmp_path):
    """run.py goes on after an image it cannot process; the run fails when no image got labels."""
    ctx = _context(tmp_path)
    for name in ("a.ome.tiff", "b.ome.tiff"):
        tifffile.imwrite(ctx.inputs["infolder"] / name, np.zeros((4, 4), np.uint16))
    with pytest.raises(RuntimeError, match="No labels were written"):
        wrapper.check_outputs(ctx)
    tifffile.imwrite(ctx.outputs["outfolder"] / "a.ome.tiff", np.zeros((4, 4), np.uint16))
    wrapper.check_outputs(ctx)  # one of two: a warning only


def _instructions(keyword):
    lines = (ROOT / "Dockerfile").read_text().splitlines()
    return [line.split(None, 1)[1] for line in lines if line.upper().startswith(keyword + " ")]


def test_dockerfile_uses_wrapper_entrypoint():
    assert "wrapper.py" in _instructions("ENTRYPOINT")[-1]


def test_base_images_are_fully_qualified():
    for base in _instructions("FROM"):
        assert "." in base.split()[0].split("/")[0], base


def test_copied_images_are_fully_qualified():
    for copy in _instructions("COPY"):
        if copy.startswith("--from="):
            assert "." in copy.split()[0][len("--from="):].split("/")[0], copy


def test_no_user_switch():
    assert _instructions("USER") == []


def test_template_pinned_to_one_tag():
    tags = {line.split("bilayers-auto-container.git@")[1].split('"')[0].split()[0]
            for path in ("Dockerfile", "requirements-dev.txt")
            for line in (ROOT / path).read_text().splitlines() if "bilayers-auto-container.git@" in line}
    assert len(tags) == 1, tags


def test_no_descriptor_shadows_config():
    """The Slurm client reads descriptor.json/descriptor.yaml before config.yaml."""
    assert not [name for name in ("descriptor.json", "descriptor.yaml") if (ROOT / name).exists()]


def test_test_data_present():
    assert sorted(path.name for path in (DATA / "in").iterdir()) == ["nuclei3d.ome.zarr", "nuclei5d.ome.zarr"]
    labels = tifffile.imread(DATA / "expected" / "nuclei5d.ome.tif")
    assert labels.dtype == np.uint16 and labels.shape == (2, 31, 61, 57)


# Each case: the image on OME-Zarr test images, run like the Slurm client runs it, gives the labels of the
# original container (maartenpaul/w_nucleisegmentation-stardist5d:v1.2.2) on the same images and values.
CASES = {
    "defaults": ("in", "expected", {}),
    "all-channels-one-plane": ("in", "expected-select", {"nuc_channel": -1, "z_slices": 10}),
    "tiled": ("in-tiled", "expected-tiled", {"tile_size_x": 256, "tile_size_y": 256, "block_overlap": 64}),
    # auto tiling off with block processing: the same prediction as the tiled case
    "big-image": ("in-tiled", "expected-tiled", {"tile_size_x": 256, "tile_size_y": 256, "block_overlap": 64,
                                                 "auto_tiling": False, "big_image": True}),
}
# The container tests check the results within margins (result quality), not identity: label images by
# foreground Dice (min 0.9) and object count (within 5%), as bilayers_auto.compare does.
MIN_DICE, COUNT_RTOL = 0.9, 0.05


@pytest.mark.container
@pytest.mark.parametrize("case", CASES)
def test_container_reproduces_reference_run(case, tmp_path):
    """container_test compares every expected label image with its output and fails outside the margins."""
    sample, expected, params = CASES[case]
    outputs = container_test(CONFIG, sample=DATA / sample, expected=DATA / expected, params=params,
                             build=case == "defaults", keep=tmp_path / "job", min_dice=MIN_DICE,
                             count_rtol=COUNT_RTOL)
    names = {path.name for path in outputs}
    for reference in sorted((DATA / expected).iterdir()):
        assert reference.name.replace(".ome.tif", "_labels.ome.tiff") in names


PIXEL_SIZE = 0.325  # a pixel size (micrometres) given to copies of the test images, which their labels must get


def _with_pixel_size(source, dest):
    """A copy of the OME-Zarr images in ``source`` with Y/X pixel size PIXEL_SIZE (the test images have 1)."""
    shutil.copytree(source, dest)
    for attrs_file in dest.glob("*.zarr/.zattrs"):
        attrs = json.loads(attrs_file.read_text())
        for dataset in attrs["multiscales"][0]["datasets"]:
            for transform in dataset["coordinateTransformations"]:
                if transform["type"] == "scale":
                    transform["scale"][-2:] = [value * PIXEL_SIZE for value in transform["scale"][-2:]]
        attrs_file.write_text(json.dumps(attrs, indent=2))
    return dest


def _level0_scale(group):
    """The pixel size per axis of an OME-Zarr image's full-resolution level."""
    multiscale = group.attrs["multiscales"][0]
    axes = [axis["name"] if isinstance(axis, dict) else axis for axis in multiscale["axes"]]
    [scale] = [transform["scale"] for transform in multiscale["datasets"][0]["coordinateTransformations"]
               if transform["type"] == "scale"]
    return dict(zip(axes, scale))


@pytest.mark.container
def test_container_labels_inside_image_copy(tmp_path):
    """output_labels_only=false: the labels are written into an OME-Zarr copy of each input image, with the
    image's pixel sizes."""
    import zarr

    container_test(CONFIG, sample=_with_pixel_size(DATA / "in", tmp_path / "in"),
                   params={"output_labels_only": False}, build=False, keep=tmp_path / "job")
    out = tmp_path / "job" / "data" / "out"
    for name in ("nuclei3d", "nuclei5d"):
        image = zarr.open_group(str(out / f"{name}.ome.zarr"), mode="r")
        assert image["labels"].attrs["labels"] == [name]
        label_group = image["labels"][name]
        assert "image-label" in label_group.attrs
        image_scale, label_scale = _level0_scale(image), _level0_scale(label_group)
        assert image_scale["x"] == pytest.approx(PIXEL_SIZE)
        axes = [axis for axis in image_scale if axis in label_scale and axis != "c"]
        assert {a: label_scale[a] for a in axes} == pytest.approx({a: image_scale[a] for a in axes})
        labels = np.asarray(label_group[label_group.attrs["multiscales"][0]["datasets"][0]["path"]])
        expected = tifffile.imread(DATA / "expected" / f"{name}.ome.tif")
        ok, detail = compare_images(np.squeeze(labels), np.squeeze(expected), min_dice=MIN_DICE, mode="labels",
                                    count_rtol=COUNT_RTOL)
        assert ok, f"{name}: {detail}"
    assert yaml.safe_load((out / "parameters.yaml").read_text())["output"]["output_labels_only"] is False
