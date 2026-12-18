import time
from pathlib import Path
from uuid import uuid4

import cf

from ppfix.chunking import get_nemochunking, get_umchunking
from ppfix.provenance import add_provenance, provenance_libraries
from ppfix.utils import meta2attr, meta2filename


def _format_gib(num_bytes: int) -> float:
    return num_bytes / (1024 ** 3)

def rechunk_existing_netcdf(filename, outfilename, metadata, section, kwchoices, fix=None):
    """
    Rechunk an existing netCDF file with the specified properties and chunk sizes.

    Parameters:
    - filename: Path to the existing netCDF file.
    - outfilename: Path where the rechunked netCDF file will be saved.
    - metadata: Metadata configuration.
    - section: Section of the metadata to use for properties.   
    - chunks: Tuple specifying the new chunk sizes.
    - kwchoices: Additional keyword arguments for the cf.write function.

    Returns:
    - None
    """

    if section in ['model_ocean', 'model_seaice']:
        chunk_algorithm = get_nemochunking
    elif section == 'model_atmos':
        chunk_algorithm = get_umchunking
    else:
        raise ValueError(f"Unsupported section '{section}' for rechunking.")

  
    t1 = time.perf_counter()
    fields = cf.read(str(filename))
    if fix is not None:
        fields = fix(fields, str(filename))
    tr = time.perf_counter() - t1
    print(f'Time to read [{filename}] took {tr:.2f} seconds')
    tracking_id = str(uuid4())
    ta = time.perf_counter()
    provenance_packages = provenance_libraries(metadata, section)
    for v in fields:
        globals=meta2attr(metadata, v, section)
        meta2filename(metadata, v, filename)
        globals = add_provenance(
            v, globals, outfilename, libraries=provenance_packages
        )
        chunks = chunk_algorithm(v)
        if chunks is not None:
            v.nc_set_dataset_chunksizes(tuple(chunks))
            v.data.rechunk(tuple(chunks), inplace=True)
        if hasattr(v,'uuid'):
            v.set_property('tracking_id', v.get_property('uuid'))
        elif not hasattr(v, 'tracking_id'):
            v.set_property('tracking_id', tracking_id)
    globals.append('tracking_id')
        
    cf.write(fields, str(outfilename), global_attributes=globals, **kwchoices)
    t2 = time.perf_counter() - ta
    output_size = None
    outpath = Path(outfilename)
    if outpath.exists():
        output_size = outpath.stat().st_size

    if output_size is None:
        print(f'Total time for chunking {filename} was {t2:.2f} seconds')
    else:
        print(
            f'Total time for chunking {filename} was {t2:.2f} seconds; '
            f'output size {output_size} bytes ({_format_gib(output_size):.2f} GiB)'
        )
    