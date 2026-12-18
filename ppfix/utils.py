import ast
import os
import re


def _clean_metadata_value(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _metadata_mapping(section, option):
    raw_value = section.get(option)
    if raw_value is None:
        return {}

    raw_value = _clean_metadata_value(raw_value)
    try:
        parsed = ast.literal_eval(raw_value)
    except (SyntaxError, ValueError):
        return {}

    return parsed if isinstance(parsed, dict) else {}

def meta2output(metadata):
    """ 
    Generate a dictionary of write options from the metadata.conf file.
    """
    write_kwargs = {}
    if 'output' in metadata.sections():
        print(f'Using output section from metadata for write options: {metadata["output"]}')
        expected = ['compress', 'single', 'dataset_chunks', 'remove_properties']
        for key, value in metadata['output'].items():
            if key not in expected:
                print(f'Warning: unexpected key "{key}" in output section of metadata; ignoring it.')
        if 'compress' in metadata['output']:
            write_kwargs['compress'] = metadata.getint('output', 'compress')
        if 'single' in metadata['output']:
            write_kwargs['single'] = metadata.getboolean('output', 'single')
        if 'dataset_chunks' in metadata['output']:
            write_kwargs['dataset_chunks'] = metadata.get('output', 'dataset_chunks')
    return write_kwargs

def meta2attr(metadata, field, component):

    """Copy metadata sections onto a cf.Field as field properties.


    Parameters
    ----------
    metadata:
        A configparser.ConfigParser instance created from metadata.conf.
    field:
        A cf.Field object that will receive the properties.
    component:
        The model component section to copy, for example model_atmos,
        model_ocean, or model_seaice. The bare names atmos/ocean/seaice
        are also accepted.
    """

    globals = []

    if component in metadata:
        component_section = component
    else:
        component_section = f'model_{component}'

    sections = ['General', 'run_specific', 'model_general']
    if component_section in metadata:
        sections.append(component_section)

    for section in sections:
        for key, value in metadata[section].items():
            field.set_property(key, _clean_metadata_value(value))
            globals.append(key)

    if 'simulations' in metadata and 'ensemble' in metadata['simulations']:
        runid = field.get_property('runid', None)
        if runid is not None:
            variant_map = _metadata_mapping(metadata['simulations'], 'ensemble')
            if runid in variant_map:
                field.set_property('variant_id', variant_map[runid])
        globals.append('variant_id')

        # Other [simulations] mappings (e.g. creators) are keyed by variant_id.
        variant_id = field.get_property('variant_id', None)
        for key in metadata['simulations']:
            if key == 'ensemble' or variant_id is None:
                continue
            mapping = _metadata_mapping(metadata['simulations'], key)
            if variant_id in mapping:
                field.set_property(key, mapping[variant_id])
                globals.append(key)

    for key in meta2remove(metadata):
        field.del_property(key, None)
        while key in globals:
            globals.remove(key)

    return globals

def meta2remove(metadata):
    """
    Return the field properties listed in [output] remove_properties
    (comma or whitespace separated) which should be deleted from output.
    """
    if 'output' not in metadata:
        return []
    raw_value = metadata['output'].get('remove_properties', '')
    return [p for p in re.split(r'[\s,]+', _clean_metadata_value(raw_value)) if p]

def build_simulation_name(metadata):
    """ 
    Create simulation name from metadata.conf information
    """
    project = metadata['General'].get('activity_id', 'unknown')
    experiment = metadata['General'].get('experiment', 'unknown')
    runid = metadata['run_specific'].get('runid', 'unknown')
    return f'{project}_{experiment}_{runid}'

def make_output_file_name(simulation, properties):
    """
    Returns the constructed output filename.
    """

    variable = properties['cmip6_variable']
    if variable in ['unknown','expression']:
        variable = ''

    if properties['zonal_cell_method'] in ['Mean','mean']:
        filename = f"{simulation}__{properties['cms_table']}zm__{properties['start_date']}__{properties['temporal_cell_method']}__{properties['identity']}__{properties['cms_vcoord']}__{variable}.nc"
    else:
        filename = f"{simulation}__{properties['cms_table']}__{properties['start_date']}__{properties['temporal_cell_method']}__{properties['identity']}__{properties['cms_vcoord']}__{variable}.nc"
    suffix = properties.get('output_name_suffix')
    if suffix:
        filename = f'{filename[:-3]}__{suffix}.nc'
    filename = filename.lower()
    return filename

def meta2filename(metadata, field, filename):
    """
    Set field properties from elements of the source file name.

    The [filename_metadata] section holds a ``template`` such as
    ``('_', [(0, 'short_name'), (1, 'temp_output')])``: the splitter,
    followed by (element index, property name) pairs. The file name is
    taken without its directory and ``.nc`` suffix. An existing property
    is kept, with a warning if the file name implies a different value.
    A file name with too few elements raises ValueError.
    """
    if 'filename_metadata' not in metadata or 'template' not in metadata['filename_metadata']:
        return

    template = ast.literal_eval(_clean_metadata_value(metadata['filename_metadata']['template']))
    try:
        splitter, pairs = template
        pairs = [(int(index), str(name)) for index, name in pairs]
    except (TypeError, ValueError):
        raise ValueError(
            "[filename_metadata] template must look like "
            "('_', [(0, 'short_name'), (1, 'temp_output')])"
        )

    stem = os.path.basename(str(filename))
    if stem.endswith('.nc'):
        stem = stem[:-3]
    elements = stem.split(splitter)

    for index, name in pairs:
        try:
            value = elements[index]
        except IndexError:
            raise ValueError(
                f'{filename}: no element {index} after splitting on {splitter!r}'
            )
        existing = field.get_property(name, None)
        if existing is None:
            field.set_property(name, value)
        elif existing != value:
            print(f'Warning: {filename}: keeping existing {name}={existing!r}, '
                  f'not {value!r} from the file name')
