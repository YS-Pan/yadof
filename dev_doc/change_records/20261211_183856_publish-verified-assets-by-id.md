# 2026-12-11 18:38 - Publish validated assets by release ID

The first 0.9.4 build passed MSI acceptance and created an empty draft, but
upload failed with `release not found`. Looking up the draft by tag returned 404.
The authenticated release list and ID lookup both returned the expected draft.

The release workflow now looks up drafts in the authenticated list, binds the
upload to the exact tag, source commit and release ID and checks each server
digest before publication. Retries reuse files whose digests already match.
Published releases and drafts targeting other commits remain protected. If
publication fails, Actions retains the accepted build for one day. The
runtime and the installer payload policy are unchanged.
