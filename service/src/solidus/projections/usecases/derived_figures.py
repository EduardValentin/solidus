from solidus.kernel.facade import DERIVED_FIGURES, METRIC_NAMES, short_label

DERIVED_LABELS = {name: short_label(METRIC_NAMES[name]) for name in DERIVED_FIGURES}
