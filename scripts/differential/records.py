"""Every record of one run."""
from differential.frontends import (
    COMBOS,
    ENVIRONMENT,
    PINNED,
    backend_records,
    registry_backend,
    selected,
)
from differential.probes import probe_records
from differential.standins import fixed_versions, stand_ins
from differential.symbols import symbol_records
from differential.texts import pure_records, readings_records


def records(lines, backends=None, pinned=False):
    """Every record of *lines*. *backends* names pinned stubs or registry ids; *pinned* drops the rest."""
    names = backends or list(PINNED) + ([] if pinned else list(ENVIRONMENT))
    pinned_names = [name for name in names if name in PINNED]
    # a notation line holds codes, not a text for a voice
    spoken = [line for line in lines if not any(tag.startswith("notation:") for tag in line.tags)]
    with stand_ins(), fixed_versions():
        yield from pure_records(lines)
        yield from symbol_records()
        yield from probe_records()
        for name in pinned_names:
            factory, make_config = PINNED[name]
            yield from backend_records(
                name, factory, make_config, spoken,
                lambda line, name=name: [combo for combo in COMBOS if selected(name, line, combo, pinned_names)])
    if not pinned:
        yield from readings_records(spoken)
    for name in names:
        if name not in PINNED:
            factory, langs, make_config = registry_backend(name)
            yield from backend_records(
                name, factory, make_config, [line for line in spoken if langs is None or line.lang in langs],
                lambda line: COMBOS)
