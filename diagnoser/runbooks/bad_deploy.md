# Faulty release
Signs: new code errors (KeyError, TypeError, missing config) starting soon after a version change.
Fix:
1. Confirm the errors began after the release.
2. Roll back to the previous version.
3. Reproduce the error in a test, fix it, then release again.
