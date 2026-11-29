# Larkspur infrastructure

Larkspur sells books online. Acme Books bought the company in 2026. This repository holds the Google Cloud
infrastructure of Larkspur's shop, one environment, one project.

## What is here

- `infra/`: the network, the load balancer in front of the shop, the shop and the order worker on Cloud Run,
  the database, the buckets, the order topic and the service accounts, in Terraform.
- `infra/admin.tf`: an admin VM, added for the database migration.

## Rules we agreed

- Production runs in `europe-west1`. Customer data stays in the EU.
- The shop must survive the loss of one zone.
- Secrets go in Secret Manager, not in environment variables.
- Things are changed through this repository, not in the console.

Contact: platform@example.com
