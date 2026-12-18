# File blueprint for Conditional INR sampling grids

Provide NumPy-only physical axis discovery, an ordered grid digest, query rows
and coordinate normalization for validation, fitting and viewing. Avoid eager
Torch imports. Resolve declared axis keys or use zero-based indices. Require
finite numeric one-dimensional vectors matching their own field dimension.

Starting from the immutable field descriptor, allow sampling extents, axis
values and declared observation metadata to change. Preserve rank, dtype,
remaining metadata and all static arrays. Hash the normalized field layout and
key declaration once for compatibility. Bind ordered physical values, lengths
and per-field annotations to the separate grid digest. Strip declared keys
from prediction payloads without mutating evidence. Broadcast each vector
in main-array order using the field's common bounds, padding unused decoder
coordinate columns with zeros. Never pad the training observations.
