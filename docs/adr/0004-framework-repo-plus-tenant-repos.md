# One framework repository, one repository per tenant

Status: accepted (2026-11-30)

The framework serves many customer tenants, so its code is released by version from one repository and each tenant has a separate repository holding only configuration, contracts and thin workflow callers. A tenant upgrades by changing its pinned version, and one customer's data and credentials never sit beside another's.

## Consequences

Configuration schemas are a public interface and breaking them needs a major version and a migration note. Where tenant repositories live, and so whether the framework can stay private, is still open.
