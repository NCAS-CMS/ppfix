import json

import cf
from netCDF4 import Dataset

from ppfix.fix_atmosphere import write_field
from ppfix.provenance import add_provenance, provenance_libraries


def test_adds_compact_prov_json_with_runtime_versions(monkeypatch):
    versions = {
        'ppfix': '1.2.3',
        'cf-python': '4.5.6',
        'umfive': '7.8.9',
    }
    monkeypatch.setattr(
        'ppfix.provenance._runtime_versions',
        lambda libraries: {name: versions[name] for name in libraries},
    )
    field = cf.example_field(0)

    global_attributes = add_provenance(
        field, ['activity-id'], 'output.nc',
        libraries=['ppfix', 'cf-python', 'umfive'],
    )

    document = json.loads(field.get_property('provenance'))
    assert global_attributes == ['activity-id', 'provenance']
    assert document['prefix']['prov'] == 'http://www.w3.org/ns/prov#'
    assert document['entity']['ppfix:output']['prov:label'] == 'output.nc'
    assert document['agent']['ppfix:software'] == {
        'prov:type': 'prov:SoftwareAgent',
        'prov:label': 'ppfix',
        'ppfix:ppfix_version': '1.2.3',
        'ppfix:cf_python_version': '4.5.6',
        'ppfix:umfive_version': '7.8.9',
    }
    assert document['wasGeneratedBy']['ppfix:generated_output'] == {
        'prov:entity': 'ppfix:output',
        'prov:activity': 'ppfix:postprocessing',
    }


def test_provenance_omits_unconfigured_optional_libraries(monkeypatch):
    monkeypatch.setattr(
        'ppfix.provenance._runtime_versions',
        lambda libraries: {'ppfix': '1', 'cf-python': '2'},
    )
    field = cf.example_field(0)

    global_attributes = add_provenance(
        field, ['provenance', 'activity-id'], 'output.nc'
    )
    document = json.loads(field.get_property('provenance'))

    assert global_attributes == ['provenance', 'activity-id']
    assert set(document['agent']['ppfix:software']) == {
        'prov:type',
        'prov:label',
        'ppfix:ppfix_version',
        'ppfix:cf_python_version',
    }


def test_provenance_libraries_are_selected_per_component():
    from configparser import ConfigParser

    metadata = ConfigParser()
    metadata.read_string(
        '[provenance]\natmos = umfive\nocean =\nseaice =\n'
    )

    assert provenance_libraries(metadata, 'model_atmos') == [
        'ppfix', 'cf-python', 'umfive',
    ]
    assert provenance_libraries(metadata, 'model_ocean') == [
        'ppfix', 'cf-python',
    ]


def test_write_field_embeds_prov_json_as_global_metadata(tmp_path):
    field = cf.example_field(0)
    extra_properties = {
        'cms_table': 'monthly',
        'start_date': '195001',
        'temporal_cell_method': 'mean',
        'identity': 'air_temperature',
        'cms_vcoord': 'Z0',
        'cmip6_variable': 'tas',
        'zonal_cell_method': None,
    }

    write_field(
        field,
        'simulation',
        extra_properties,
        tmp_path,
        globals=[],
        provenance_packages=['ppfix', 'cf-python', 'umfive'],
    )
    output = next(tmp_path.glob('*.nc'))

    with Dataset(output) as dataset:
        document = json.loads(dataset.getncattr('provenance'))

    agent = document['agent']['ppfix:software']
    assert set(agent) >= {
        'ppfix:ppfix_version',
        'ppfix:cf_python_version',
        'ppfix:umfive_version',
    }
