# File blueprint for Conditional INR sampling grids

Provide NumPy-only physical axis discovery, an ordered grid digest, query rows
and coordinate normalization for validation, fitting and viewing. Avoid eager
Torch imports. Resolve declared axis keys or use zero-based indices. Require
finite numeric one-dimensional vectors matching their own field dimension.

Starting from the immutable field descriptor, allow only sampling extents and
axis values to change. Preserve rank, dtype, metadata and all static arrays.
Bind ordered physical values and lengths to the digest. Broadcast each vector
in main-array order using the field's common bounds, padding unused decoder
coordinate columns with zeros. Never pad the training observations.
