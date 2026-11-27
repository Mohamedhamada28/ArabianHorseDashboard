# Arabian Horse research backend

The runtime entry point is `app.main:app`. Its live services are authentication, PostgreSQL readiness and the four research workflows. Follow the [root runbook](../README.md) for provisioning, import, training and tests. The [release report](../docs/BREEDING_RELEASE.md) describes the evidence rules and API inventory.

Alembic revision `0008_research_release` publishes a read-only research view. Existing private source batches, user accounts and audit records retain their identifiers.
