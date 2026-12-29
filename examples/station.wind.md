# Share a clock across field stations

## Record
id = seismic-network
date = 2025-01-01
field = Geophysics
kind = design
source = Illustrative engineering notebook

## Observation
The readouts disagree on arrival time. The original recorder has too much timing jitter.

## Cause
Separate oscillators drift apart over the day.

## Rival
Unequal cable delays or temperature drift might explain most of the error.

## Test
Inject the same timing pulse at two receivers for a day, then check the worst alignment error and energy use.

## Needs
- clock_skew <= 100 ns | environment=underground | same=station
- power <= 1.2 W | environment=underground | same=station

## Accept
- clock_skew <= 100 ns | environment=underground
- power <= 1.2 W | environment=underground
