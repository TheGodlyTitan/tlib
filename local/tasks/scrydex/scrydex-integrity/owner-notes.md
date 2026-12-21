# Scrydex.py - Testing & Integrity

## Overview

The current testing infrastructure is working, but a mess. It is a collection
of tests that are unorganized, and cannot be decipered/maintained easily.

## Scrydex Integrity

This is a secondary project, that will be implemented as part of the github repo,
but not published as part of the PyPI install.

It serves two purposes
`1.` - Test, find, track, and report data inconsistancies within the Scrydex API.
`2.` - A project built ontop of the SDK to show how someone would use the SDK from the outside, seperate from the script examples.

```
scrydex.py
|
|- src/scrydex/
|- tests/
|- integrity/
```


## Overview

The current testing infrastrcuture is weak, and a frakenstien monster of tests
added without any real organization.