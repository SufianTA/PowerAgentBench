# Correction to the transport prediction

The frozen design called for HTTP 200 on every row. The existing public API specifies HTTP 422 with a domain receipt for an indeterminate response, and HTTP 200 for an accepted or inconsistent response. The original all-200 assertion was an error in the test. We caught this by reading the published API and response handler before obtaining the first baseline job logs. The anticipated *domain decisions*, physical cases, powers and reason requirements are unchanged.

Retain the all-200 score as `original_forecast_met` alongside a separate score under the documented HTTP contract. A status 422 with an appropriate named reason, decision and matching digest passes the documented product contract. A generic HTTP exception or an absent receipt never passes. A status 200 attached to an incorrect domain decision never passes. This correction is about wire semantics, independently from any engineering repair.
