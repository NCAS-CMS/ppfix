"""
Rechunk and re-annotate existing atmosphere netCDF files using an experiment
configuration file (model_atmos section) and an explicit runid.

Usage:
    python ncatm2nc.py CONFIG RUNID INDEX [--filelist F] [--output DIR] [--batch N]

INDEX selects the batch of BATCH files from FILELIST to process, so this can
be run as a job array.
"""
import argparse
import ast
import configparser
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
from fixes import fix  # noqa: E402
from ppfix.rechunk_file import rechunk_existing_netcdf
from ppfix.utils import build_simulation_name, meta2output

OUT = "/gws/ssde/j25a/nexcs/bnl/dyamond-5k"
BATCH = 50


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("config", type=Path, help="experiment configuration file")
    parser.add_argument("runid", help="runid (overrides any runid in the input files)")
    parser.add_argument("index", type=int, help="batch index into the file list")
    parser.add_argument("--filelist", type=Path, default=Path("filelist.txt"))
    parser.add_argument("--output", type=Path, default=Path(OUT))
    parser.add_argument("--batch", type=int, default=BATCH)
    return parser.parse_args()


def load_metadata(config: Path, runid: str) -> configparser.ConfigParser:
    if not config.is_file():
        raise FileNotFoundError(f"Configuration file {config} does not exist.")
    metadata = configparser.ConfigParser(interpolation=None)
    metadata.read(config)
    if "run_specific" not in metadata:
        metadata.add_section("run_specific")
    metadata["run_specific"]["runid"] = runid
    return metadata


def main():
    args = parse_args()
    metadata = load_metadata(args.config, args.runid)
    kwchoices = meta2output(metadata)
    ensemble = ast.literal_eval(metadata["simulations"]["ensemble"].strip())
    g = metadata["General"]
    simulation = f"{g['activity_id']}_{g['experiment']}_{ensemble[args.runid]}".lower()
    args.output.mkdir(parents=True, exist_ok=True)

    paths = [p for p in args.filelist.read_text().splitlines() if p.strip()]
    for path in paths[args.index * args.batch:(args.index + 1) * args.batch]:
        out = args.output / f"{simulation}_{Path(path).name}"
        if out.exists():
            print("SKIP exists:", out)
            continue
        tmp = out.with_name(out.name + ".part")
        rechunk_existing_netcdf(path, tmp, metadata, "model_atmos", kwchoices=kwchoices, fix=fix)
        os.rename(tmp, out)
        print("OK", out)


if __name__ == "__main__":
    main()
