# Scrydex SDK - Integrity

## Overview

This is a secondary project to the Scrydex SDK, built using the SDK as a platform.
Its goal is to check the intgrety of the data within the API, in which inconsistancys
can be found, and reported to the API maintainers.

## Architecture

The build of these checkers are seperate from the SDK, these dont validate the data itself
but rules meta to the data.

It should utilize a pytest-like system, when it can test specific resources, domains, etc.

## What this replaces

Currently we have a simple script and tester for these inconsistances (DER - Data Error Report)
This is to replace this design into a more enterpise-alike and standarized way.

## What we need

- Standard Bug Reporting Template

## Standarized Errors

The Integrity module should standarize errors to classifications of inconsistancies.

**Errors**
| Error | Decription | Example
|-|-|-|
| `IntegrityException` | Base exception | `None`
| `MissingDataError`   | Required or expected information is absent. |  A card has no rarity value.
| `InvalidDataError`   | 

```python

class (Exception):
    """
    Base exception for the integrity module.
    Can be used to catch all errors raised from this module.
    """

class (IntegrityException):

```

Category	            Description	Example
Missing Data	        Required or expected information is absent.	                               
Invalid Data	        A field contains a value that violates its expected format or constraints.	An invalid release date or malformed card ID.
Incorrect Data	        Data exists but appears to be factually wrong.	                            A card has the wrong HP value.
Inconsistent Data	    Related fields or records contradict one another.	                        A card's expansion ID references an expansion with a different set code.
Duplicate Data	        Records or values that should be unique appear more than once.	            Two cards share an ID when IDs should be unique.
Referential Integrity	A record references another record that does not exist or is incorrect.	    A card references a nonexistent expansion.
Incomplete Data	        A record is partially populated when more information is expected.	        A card has its name and ID but is missing images, types, and rarity.
Unexpected Data	        Data contains an unrecognized or unsupported value.	                        A new rarity value appears that the SDK does not recognize.
Outdated Data	        Information appears stale or has not been updated when expected.	        A card's pricing information has not been updated within the expected period.
Media Integrity	        Images or other media are missing, invalid, or incorrectly associated.	    A card's image URL returns 404 or displays another card.