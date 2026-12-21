# Scrydex Changelog

## Endpoint - Release v1.0
- API Wrapper Infrastructure 

## Scrydex.py - Release v1.0
- Scrydex API SDK

## Scrydex Integrity - Release v1.0
- Scrydex API Data Integrity Checker

Endpoint -> Scrydex.py -> Scrydex Integrity


I am looking to rewire and setup my working playground.
I want to attach to a different github repo:
[URL]: https://github.com/TheGodlyTitan/tlib

This will be the place for all my projects, until they are ready for seperation
into there own localized repository.

The goal is to be able to work on all my projects together with a single unified
workspace. And when a releasable version of a product/codebase is ready, it can
be seperated from the workspace into its own repository.

```text
AGENTS.md

.agents/                # Workspace Agent

local/                  # Agnostic Documents

endpoint/               # Endpoint Package
    docs/               # Endpoint Documentation
    examples/           # Endpoint Example-Driven Developement
    README              # Endpoint README
    LICENSE             # Endpoint License
    pyproject.toml      # Endpoint Python Configuration
    src/endpoint        # Endpoint Codebase

integrity/              # Integrity Package
    README              # Integrity README
    pyproject.toml      # Integrity Python Configuration
    src/integrity       # Integrity Codebase
    tests/              # Integrity Tests

scrydex/                # Scrydex Package
    README              # Scrydex README
    LICENSE             # Scrydex LICENSE
    docs/               # Scrydex Documentation
    examples/           # Scrydex Examples
    src/scrydex         # Scrydex Codebase
    tests/              # Scrydex Tests
        intergration/
        support/
        unit/
        conftest.py

icollect/               # iCollect Package
    README              # iCollect README
    LICENSE             # iCollect LICENSE
    ...                 # iCollect Codebase
```