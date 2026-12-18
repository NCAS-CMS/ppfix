# Throwaway test: run scripts/ncatm2nc.py on the real file in tdata/.
# Output is left in tdata/out/ for inspection.
import os
import subprocess
import sys
from pathlib import Path

import cf
import pytest

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'tdata' / 'n2560eg1.nc'
CONFIG = ROOT / 'experiment_configs' / 'n2560-dyamond.conf'
OUTDIR = ROOT / 'tdata' / 'out'
RUNID = 'u-bi599'

pytestmark = pytest.mark.skipif(not INPUT.exists(), reason='tdata file not present')


def test_ncatm2nc_on_real_dyamond_file(tmp_path):
    OUTDIR.mkdir(exist_ok=True)
    expected = OUTDIR / f'hrcm_dyamond_{RUNID}_{INPUT.name}'
    expected.unlink(missing_ok=True)

    filelist = tmp_path / 'filelist.txt'
    filelist.write_text(f'{INPUT}\n')
    subprocess.run(
        [sys.executable, str(ROOT / 'scripts' / 'ncatm2nc.py'), str(CONFIG), RUNID, '0',
         '--filelist', str(filelist), '--output', str(OUTDIR)],
        check=True, cwd=ROOT, env={**os.environ, 'PYTHONPATH': str(ROOT)},
    )

    assert expected.exists()
    (field,) = cf.read(str(expected))
    props = field.properties()
    print(f'\nOutput: {expected}')
    for key in sorted(props):
        print(f'  {key} = {props[key]!r}')
    print('  dtype =', field.dtype, ' shape =', field.shape)
    print('  dataset chunks =', field.nc_dataset_chunksizes())

    assert props['runid'] == RUNID
    assert props['variant_id'] == 'r3i1f1p1'
    assert props['creators'] == 'Malcolm Roberts'
    assert props['activity_id'] == 'HRCM'
    assert props['further_info_url'] == 'https://simulations.ncas.ac.uk/hrcm/dyamond'
    assert props['grid'] == 'Native N2560 grid; 5120 x 3840 longitude/latitude'
    assert 'tracking_id' in props
    assert 'model' not in props
    assert 'institution_id' not in props
    assert field.dtype == 'float32'
    assert field.shape == (1, 6, 3841, 5120)
