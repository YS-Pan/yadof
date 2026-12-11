"""Short user-editable settings for the starter workspace."""

EVALUATION_MODE = "local"
# Extra files to return after a distributed job, e.g. ("*.py", "*.csv").
# Use () for no extras. rawData.zip is always returned.
HTCONDOR_RETURN_FILES = ("*.py",)
OPTIMIZE_POPULATION_SIZE = 8
OPTIMIZE_SMOKE_TEST_ENABLED = True
