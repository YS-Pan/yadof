# File blueprint for Conditional INR variable-grid training data

Dispatch to dense training when all physical grids agree. Otherwise combine
fields into one row per design. Preserve real targets and coordinates together,
omit constant slots and assign stable field IDs. Limit varying fields to three
coordinate dimensions. Normalize over the joint physical span of each field.

Use per-position scaling for a shared field, and a design-balanced center and
variance for a variable field. Return the first grid and compatible inverse
scaler for predicted rawData, plus all per-design observations for training.
Recovery repeats this construction on the recorded prefix before checking the
checkpoint signature. Hash ordered samples with the declared annotation keys
and retain that declaration alongside the sanitized prediction templates.
