# Recover a fast stellar readout

## Record
id = stellar-readout
date = 2018-01-01
field = Optical astronomy
kind = question
source = Example requirement for rechecking the VERITAS array

## Observation
The readout is too slow to capture the fluctuations of starlight at different telescopes.

## Cause
The sample rate of the digitizer might limit timing resolution.

## Rival
Even fast electronics will not remove correlated noise.

## Test
Compare the independently delayed intensity streams at the same array.

## Needs
- sample_rate >= 200 MS/s | facility=VERITAS
