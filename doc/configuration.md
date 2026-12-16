# Configuration file documentation

This is a starting point, written from the code in `ppfix/utils.py` and `scripts/ncatm2nc.py`.
Worked examples are in `experiment_configs/`, for instance `n2560-dyamond.conf`.

## Format

Configuration files are INI files read with `configparser` (interpolation switched off).
A value can continue on following lines if they are indented.
If a value begins and ends with the same quote character, the outer quotes are removed.
Values that are Python literals (dictionaries, tuples) are read with `ast.literal_eval`.

## How sections are used

| Section | Becomes | Notes |
|---|---|---|
| `[General]` | Global attributes | Common to every experiment and component |
| `[run_specific]` | Global attributes | `runid` is the main entry, see below |
| `[model_general]` | Global attributes | Model description shared by all components |
| `[model_atmos]`, `[model_ocean]`, `[model_seaice]` | Global attributes | Only the section for the component being processed is used |
| `[simulations]` | Attributes chosen by `variant_id` | See below |
| `[output]` | Write options, not attributes | See below |
| `[filename_metadata]` | Variable attributes | See below |

Every key in `[General]`, `[run_specific]`, `[model_general]` and the component section is set as an attribute on each field, and is written as a global attribute.
The key name is used verbatim as the attribute name.

## `[run_specific]`

`runid` identifies the source run.
`scripts/ncatm2nc.py` overwrites it with its `RUNID` command-line argument, so the value in the file is a placeholder (`'*${RUNID}*'` in the examples).

## `[simulations]`

Entries are dictionary literals.

- `ensemble` maps a `runid` to a `variant_id`.
  The field's `runid` attribute is looked up, and `variant_id` is set (and written as a global attribute) from it.
- Every other key, for example `creators`, maps a `variant_id` to a value.
  It sets an attribute of the same name from the entry for this field's `variant_id`.
- A dictionary that cannot be parsed is silently ignored.

`scripts/ncatm2nc.py` also uses `ensemble` to build output names of the form `<activity_id>_<experiment>_<variant_id>_<original name>`, in lower case.
`activity_id` and `experiment` come from `[General]`.

## `[output]`

These control how files are written and are not attributes.
Unknown keys produce a warning and are ignored.

| Key | Meaning |
|---|---|
| `compress` | Integer deflate level, passed to `cf.write` |
| `single` | `True` or `False`, passed to `cf.write` as its `single` option |
| `dataset_chunks` | Dataset chunk size, for example `4 MiB`. It is ignored if the processing defines its own chunking scheme |
| `remove_properties` | Attributes to delete from the output, separated by commas or whitespace. Use it for properties inherited from the input files |

`single = True` converted all 64-bit floating point data in the files we wrote with cf 3.21.0, which included time coordinates and their bounds.
If time must stay 64-bit, set `single = False` and cast the field data separately.

## `[filename_metadata]`

Promotes parts of the source file name into variable attributes.

```ini
[filename_metadata]
template = ('_', [(0, 'short_name'), (1, 'temp_output')])
```

- The first item is the splitter.
  The second is a list of (element index, attribute name) pairs.
- The source file name is used without its directory and its `.nc` suffix.
  For `cape_15min_HadGEM3-GA71_N2560_20160801.nc` this gives `short_name = cape` and `temp_output = 15min`.
- The values are set as variable attributes, not global attributes.
- An attribute that already exists is kept.
  If its value differs from the file name, a warning is printed.
- A file name with too few elements raises an error naming the file.
- If the section or the `template` key is missing, nothing happens.

## Not yet documented

- Which scripts under `examples/` read which sections.
- The ocean and sea-ice sections (`[model_ocean]`, `[model_seaice]`), and the NEMO processing.
- Any option not listed above that a particular experiment file uses.
