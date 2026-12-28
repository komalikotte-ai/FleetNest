# FleetNest Product specification

## Product goal
Fleet, dispatch, driver, maintenance and operating-cost management.

## Main capabilities
- Multi-entity operations dashboard with live aggregates.
- Record creation, search, update, archive and workflow transitions.
- Audit activity feed with actor and timestamp.
- Due-date attention queue and CSV reporting.
- SQLite persistence and API validation.
- OpenAPI documentation and automated CI.

## Domain rules
- A vehicle under maintenance cannot be dispatched.
- Unavailable drivers cannot be assigned to new trips.
- A trip needs a driver, vehicle and destination before dispatch.
- Completed work orders remain available as service history.

## Roles to implement in the next iteration
- Administrator: workspace configuration and full access.
- Operator: create and update assigned records.
- Reviewer: approve or reject eligible workflow items.
- Read-only stakeholder: dashboards and reports.
