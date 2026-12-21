# Scrydex.py - Integrity

## Overview

`scrydex.py` Integrity is a platform that utzlized the python SDK to ensure the data within the
SDK is true, and follows the schema. It finds data inconsistancies within the API.

## Usage Ideas

Utalize the testing infrastrucutre that already exists for the SDK
seperate tests/integrity/ to contain the tests, with a seperate command
to run. It should not be used when testing the general SDK.

## Questions
*What seperates the integrity package from the built-in SDK pydantic validation?*
- The Pydanic validation is what turns the data into models, and assumes a specific
  schema. It will catch schema drift itself, but not data thats incorrect. ?

## Testing Ideas
**Cards**
- Cards with `null` `rarity`, has matching `null` `rarity_code`
- Cards are unique, and there is no duplicated entries

## Known API Data Inconsistancy issues

We can use the known inconistancies as the base of what we need to test for, and
work around building checks that can catch the existing ones, and expand to new ones
using the infrastrcture built around the known.

## Failure Reporting

Checks -> Checks and generates the findings
Tests  -> Reports if findings were found

## Intergrity Data Handling

The package should use a seperate configuration than the SDK Development configuration
Since this deals with the API data directly, it should ensure that the fetching of data
is timed with a valid ttl. 

This can work both ways - What the config for the Integrity needs can be handled in two ways
- Implement directly in the SDK configuration options
- Special integrity config subclass

The deciding factor should be determained by a couple simple questions:
- Is the option valuable to enough potential users to warrent a dedicated configuration value?
- Does this option directly change how the SDK operates, or is it simply just local to the Integrity package?