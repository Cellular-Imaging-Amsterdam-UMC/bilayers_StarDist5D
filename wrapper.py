"""bilayers container entrypoint.

Resolves the values the Slurm client passes (see config.yaml), converts OME-Zarr/TIFF where the
tool needs it, runs the tool and writes RO-Crate metadata.

The tool is the BIAFLOWS wrapper of W_NucleiSegmentation-Stardist5d (``/app/biaflows/run.py``, unchanged),
called BIAFLOWS style (``--infolder --outfolder --gtfolder --local -nmc --<id> <value>``).
"""
import json
import logging
import os
from pathlib import Path

from bilayers_auto import run
from bilayers_auto.biaflows import biaflows_tool, descriptor_from_bilayers
from bilayers_auto.conversion import find_images, image_stem
from bilayers_auto.labels import RESERVED_PARAMS

CONFIG = Path(__file__).with_name("config.yaml")
BIAFLOWS_WRAPPER = ["python", "/app/biaflows/run.py"]
logger = logging.getLogger("bilayers_auto")


def stardist5d(ctx):
    """Run the BIAFLOWS wrapper on the (converted) input folder."""
    # BiaflowsJob (local mode) types its parameters from a descriptor.json: write it from config.yaml,
    # without the parameters bilayers_auto handles itself (output_labels_only), which it does not get
    descriptor = descriptor_from_bilayers(ctx.spec)
    descriptor["inputs"] = [param for param in descriptor["inputs"] if param["id"] not in RESERVED_PARAMS]
    descriptor_file = ctx.workdir / "descriptor.json"
    descriptor_file.write_text(json.dumps(descriptor, indent=2), encoding="utf-8")
    # BIAFLOWS' prepare_data makes $HOME/standalone/tmp (and Keras/matplotlib their config folders):
    # keep them in the staging folder, as HOME may be unset or read-only on Slurm (Singularity)
    home = ctx.workdir / "home"
    home.mkdir(exist_ok=True)
    os.environ["HOME"] = str(home)
    biaflows_tool([*BIAFLOWS_WRAPPER, "--descriptor", str(descriptor_file)])(ctx)
    check_outputs(ctx)


def check_outputs(ctx):
    """run.py reports an image it cannot process (e.g. a channel, time point or Z plane it does not have)
    and goes on with the next one: say which images got no labels, and fail when none did."""
    produced = {image_stem(path) for path in find_images(ctx.outputs["outfolder"])}
    images = find_images(ctx.inputs["infolder"])
    missing = [path.name for path in images if image_stem(path) not in produced]
    if images and len(missing) == len(images):
        raise RuntimeError(f"No labels were written for any input image ({', '.join(missing)}); "
                           "see run.py's 'Error processing' messages above")
    if missing:
        logger.warning("No labels were written for %s; see run.py's 'Error processing' messages above",
                       ", ".join(missing))


if __name__ == "__main__":
    raise SystemExit(run(spec=CONFIG, tool=stardist5d))
