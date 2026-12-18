import json
import re
from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path

import cf

_PPFIX_NS = 'https://github.com/NCAS-CMS/ppfix#'
_BASE_LIBRARIES = ('ppfix', 'cf-python')


def provenance_libraries(metadata, component: str) -> list[str]:
    """Return base and component-specific libraries declared for provenance."""
    libraries = list(_BASE_LIBRARIES)
    if 'provenance' in metadata:
        component_name = component.removeprefix('model_')
        configured = metadata['provenance'].get(component_name, '')
        libraries.extend(
            name for name in re.split(r'[\s,]+', configured.strip())
            if name and name not in libraries
        )
    return libraries


def _runtime_versions(libraries: Sequence[str]) -> dict[str, str]:
    versions = {
        'ppfix': version('ppfix'),
        'cf-python': str(cf.__version__),
    }
    for library in libraries:
        if library not in versions:
            versions[library] = version(library)
    return versions


def add_provenance(
    field: cf.Field,
    global_attributes: list[str] | None,
    output_path: str | Path,
    libraries: Sequence[str] = _BASE_LIBRARIES,
) -> list[str]:
    versions = _runtime_versions(libraries)
    output_name = Path(output_path).name
    version_attributes = {
        f'ppfix:{library.replace("-", "_")}_version': library_version
        for library, library_version in versions.items()
    }
    document = {
        'prefix': {
            'prov': 'http://www.w3.org/ns/prov#',
            'ppfix': _PPFIX_NS,
        },
        'entity': {
            'ppfix:output': {
                'prov:type': 'prov:Entity',
                'prov:label': output_name,
            },
        },
        'activity': {
            'ppfix:postprocessing': {
                'prov:type': 'ppfix:postprocessing',
                'prov:label': 'ppfix post-processing',
            },
        },
        'agent': {
            'ppfix:software': {
                'prov:type': 'prov:SoftwareAgent',
                'prov:label': 'ppfix',
                **version_attributes,
            },
        },
        'wasGeneratedBy': {
            'ppfix:generated_output': {
                'prov:entity': 'ppfix:output',
                'prov:activity': 'ppfix:postprocessing',
            },
        },
        'wasAssociatedWith': {
            'ppfix:software_performed_postprocessing': {
                'prov:activity': 'ppfix:postprocessing',
                'prov:agent': 'ppfix:software',
            },
        },
    }
    field.set_property(
        'provenance',
        json.dumps(document, separators=(',', ':'), sort_keys=True),
    )

    attributes = list(global_attributes or ())
    if 'provenance' not in attributes:
        attributes.append('provenance')
    return attributes
