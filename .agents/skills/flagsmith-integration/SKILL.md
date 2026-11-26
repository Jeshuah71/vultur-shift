---
name: flagsmith-integration
description: Use when integrating, debugging, or testing Flagsmith SDKs, Management APIs, feature flags, or self-hosted environments in FlagForge.
---

# Flagsmith Integration

## Purpose

Implement reliable and secure integrations with self-hosted Flagsmith while helping the human developer understand the underlying concepts.

## Local environment

- Flagsmith base URL: http://localhost:8000
- SDK API base URL: http://localhost:8000/api/v1/
- Development platform: macOS ARM64
- Infrastructure: Docker Compose and PostgreSQL

## Authentication

- Use FLAGSMITH_ENVIRONMENT_KEY for SDK requests.
- Use FLAGSMITH_MANAGEMENT_KEY for administrative requests.
- Never print, hardcode, or commit credentials.
- Request only the permissions necessary for the task.

## Workflow

1. Identify whether the task requires the SDK API or Management API.
2. Consult official documentation or inspect the local API schema.
3. Verify the endpoint, request format, authentication, and expected response.
4. Explain the integration to the developer.
5. Start with a read-only request.
6. Validate the HTTP response and data structure.
7. Obtain human approval before modifying remote configuration.
8. Implement error handling and relevant tests.
9. Report actual results and unresolved limitations.

## Safety requirements

- Never modify production environments.
- Use isolated testing environments.
- Verify the target environment before administrative operations.
- Preserve the original configuration before approved modifications.
- Restore the original configuration after controlled experiments.
- Never disable authentication or bypass permissions.

## Official references

- https://docs.flagsmith.com/
- https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview
- https://github.com/Flagsmith/flagsmith

## Expected output

- Integration objective
- API or SDK selected
- Implementation explanation
- Security considerations
- Validation results
- Remaining issues
- Concepts learned by the developer