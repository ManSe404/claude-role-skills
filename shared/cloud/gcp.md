# Google Cloud

Everything Google Cloud-specific a cloud skill needs to read. The scripts read `gcp.json` (resource types, exposure
rules, review checks, the price list); this file is for Claude. Facts marked [high] were checked against
docs.cloud.google.com on 2026-11-29; [med] are from memory or from the shape of the API; check a limit or a price again
when a decision depends on it.

## Infrastructure code

`cloud_inventory.py` reads Terraform (`google_*`, also through a `google-beta` provider block). The normal form of a
type is the Cloud Asset Inventory asset type, such as `sqladmin.googleapis.com/Instance` or `run.googleapis.com/Service`,
because that is what an export lists. A Terraform resource that is a setting of another one rather than a resource of
its own (an IAM grant, a bucket ACL, a Cloud NAT config) gets a name of the same shape so a check can find it; the
export does not list those, and `gcp.json` says so.

Not read: Deployment Manager configurations (the service reached end of support on 2026-03-31 [high]; its successor,
Infrastructure Manager, runs Terraform, which is read), Config Connector YAML and Pulumi. Say so on the page when a
repository holds them. What Terraform cannot tell is listed under `unresolved`, as for every provider: `count`,
`for_each`, `dynamic` blocks, remote modules, and a type `gcp.json` does not know.

## Project, region and names

- **Project**: the `project` of the `provider "google"` block, or a resource's own `project`, which wins.
- **Region**: the provider block's `region`, or a resource's own `region`, `location` or `zone`; a zone gives its region
  (`europe-west1-b` is `europe-west1`). A multi-region location stays as written (`EU`, `US`).
- **Global types**: a VPC network, its firewall rules and routes, the global load balancer parts (forwarding rule,
  proxies, URL map, backend service, certificates, SSL and Cloud Armor policies), service accounts, IAM grants,
  Pub/Sub, Secret Manager secrets and DNS have the location `global` [med for Pub/Sub and secrets: a secret's
  replication and a topic's storage policy can keep data in chosen regions].
- **Names**: the `name` attribute, except where the resource's id has its own attribute: `project_id`, `account_id`
  (service account), `secret_id`, `repository_id` (Artifact Registry), `dataset_id` and `table_id` (BigQuery),
  `bucket_id` (log bucket), `display_name` (alert policy, uptime check), `role` (an IAM grant). Most names are lowercase
  letters, digits and hyphens, up to 63 characters; a bucket name is global across all of Google Cloud, so it often
  carries the project or company [med].

Names, ids and roles are never hidden as secrets (`identifier_attrs` in `gcp.json`), unless the text has the shape of
a credential.

## Nesting

Project, VPC network, region, subnet, resource. The inventory fills each resource's `nesting` with those four levels;
a level the code does not state is `null`. A VPC network spans every region, so the region sits inside it, and a subnet
belongs to one region [med].

How to draw it in a `nested` block: one box for the project; inside it, the VPC network, with a box per region that
has a subnet, and each subnet inside its region. A resource placed in a subnet (a VM, a Cloud Run service with Direct
VPC egress) goes in that subnet's box. A resource attached to the network but not to a subnet (Cloud SQL or Memorystore
over private services access, a Cloud Router) goes in its region's box inside the network. Regional services with no
place in a network (Cloud Run without VPC egress, buckets, Artifact Registry, Cloud SQL with only a public IP) go in a
box per region inside the project and outside the network. A resource whose region is `global` is not drawn in a region
box: firewall rules sit in the network's box, the global load balancer and the global services in a box called "Global"
inside the project. A resource with no project in its code goes in a box called "Not placed by the code".

Show what matters inside a resource (the backend service and its network endpoint group under the load balancer, the
database under its instance); leave out what adds nothing (enabled APIs, IAM grants, secret versions) and say so in a
note. Draw IAM grants that open something (`allUsers`) as a note on the resource they open.

Levels: Project (only the network and the global and regional boxes open), Network (the network, regions and subnets
open), and everything open.

## Regions

Region codes and their places [high, the regions page on 2026-11-29]. For data that must stay in the EU, use a region
in the first group; Zurich and London are in Europe but not in the EU.

| Area | Regions |
|---|---|
| EU | `europe-west1` St. Ghislain, Belgium; `europe-west3` Frankfurt; `europe-west4` Eemshaven, Netherlands; `europe-west8` Milan; `europe-west9` Paris; `europe-west10` Berlin; `europe-west12` Turin; `europe-north1` Hamina, Finland; `europe-north2` Stockholm; `europe-central2` Warsaw; `europe-southwest1` Madrid |
| Europe outside the EU | `europe-west2` London; `europe-west6` Zurich |
| North America | `us-central1` Iowa; `us-east1` South Carolina; `us-east4` Virginia; `us-east5` Ohio; `us-south1` Dallas; `us-west1` Oregon; `us-west2` Los Angeles; `us-west3` Salt Lake City; `us-west4` Las Vegas; `northamerica-northeast1` Montréal; `northamerica-northeast2` Toronto; `northamerica-south1` Querétaro |
| Other | `southamerica-east1` São Paulo; `southamerica-west1` Santiago; `africa-south1` Johannesburg; `me-central1` Doha; `me-central2` Dammam; `me-west1` Tel Aviv; and twelve in Asia-Pacific, from `asia-east1` Taiwan to `australia-southeast2` Melbourne |

Every region listed has three zones (`us-central1` has four) [high]. A Cloud Storage multi-region (`EU`, `US`, `ASIA`)
keeps its data inside that area [med].

## The ladders, as Google Cloud services

The neutral options from `cloud_rules.py`, as real services.

| Ladder | Option | Google Cloud service |
|---|---|---|
| compute | managed_app_platform | App Engine standard environment, or Cloud Run deployed from source [med: pick by who runs it] |
| compute | serverless_containers | Cloud Run services (and Cloud Run jobs for batch work) |
| compute | functions | Cloud Run functions (Cloud Functions) |
| compute | kubernetes | GKE, Autopilot unless the team needs node control |
| compute | virtual_machines | Compute Engine, with a managed instance group |
| data | managed_relational | Cloud SQL for PostgreSQL or MySQL |
| data | managed_relational_scaled | The same, with read replicas; AlloyDB or Spanner when one primary is not enough [med] |
| data | managed_document | Firestore |
| data | self_managed | A database on Compute Engine |
| network | public_restricted | Public endpoints, Cloud SQL authorised networks, firewall rules with specific sources |
| network | private_data | Cloud SQL and Memorystore on private IP through private services access, Cloud Run with Direct VPC egress, Private Google Access on the subnets; only the load balancer faces the internet |
| network | fully_private | Cloud Run with internal-and-load-balancer ingress behind an external Application Load Balancer with Cloud Armor, or internal ingress behind an internal load balancer |
| network | hub_and_spoke | A Shared VPC host project, or Network Connectivity Center, with Cloud NGFW policies |
| region | one_region | One region inside the residency area |
| region | two_regions | A second region, with a Cloud SQL cross-region replica and a dual-region or multi-region bucket |
| availability | one_zone | Cloud SQL and Memorystore left zonal, a zonal GKE cluster, a single VM |
| availability | zone_redundant | Cloud SQL with `availability_type = REGIONAL`, Memorystore Standard tier, a regional GKE cluster, a regional managed instance group; Cloud Run is zone redundant by itself |
| availability | multi_region | Two regions with a tested failover, the global load balancer in front |

Limits that change a design:

- A Cloud Run service is regional, and Google keeps it running across the zones of its region: it needs no extra
  setting to survive a zone [med].
- Cloud SQL high availability (`REGIONAL`) runs a standby in a second zone and is billed at about twice the zonal rate
  for vCPU, memory and storage [med: the price list has separate Regional SKUs].
- Cloud SQL on a private IP needs private services access (a reserved range and a service networking connection) or
  Private Service Connect [med]. A public IP is the Terraform default unless `ipv4_enabled = false` [med].
- Cloud Run reaches a VPC through Direct VPC egress or a Serverless VPC Access connector; the connector is billed as VMs
  [med].
- The external Application Load Balancer is global; it reaches Cloud Run through a serverless network endpoint group,
  and Cloud Armor attaches to its backend service [med]. With internal-and-load-balancer ingress, Cloud Run still checks
  the invoker permission unless `allUsers` holds it or the check is off [med].
- Memorystore for Redis Basic tier has no replica; Standard tier keeps one in another zone [med].
- A zonal GKE cluster has its control plane in one zone; a regional one in three [med].
- An HTTPS proxy with no SSL policy uses the default one, which allows TLS 1.0 and 1.1 [med].
- Cloud NAT is regional and managed: there is no gateway per zone to price [med].

## What public exposure means

`cloud_inventory.py` decides with the rules in `gcp.json`. In words:

| Service | Public when | What closes it |
|---|---|---|
| Forwarding rule (load balancer front end) | the scheme is external, the default | an internal scheme |
| Cloud Run service | ingress takes all traffic, the default; anonymous when `allUsers` holds `roles/run.invoker` or the invoker check is off | internal ingress, or internal-and-load-balancer ingress (then it still gets what the load balancer sends) |
| Cloud Run functions (Cloud Functions) | ingress allows all, the default; anonymous with an `allUsers` invoker; a 1st gen function with only an event trigger is private | internal ingress settings |
| Cloud SQL | a public IP (the default) and an authorised network of `0.0.0.0/0`; a public IP alone is restricted to authorised networks and the Cloud SQL connectors | `ipv4_enabled = false` |
| Cloud Storage bucket | an IAM grant or ACL for `allUsers` (anonymous) or `allAuthenticatedUsers` (any Google account); with neither, restricted, because only the organisation policy keeps it closed | `public_access_prevention = "enforced"` |
| VM instance | an external IP (`access_config`) and a firewall rule in its network admitting every address; target tags are not compared, so read the rule | no `access_config` |
| GKE cluster | the control plane endpoint is public unless private or limited | a private endpoint; authorised networks make it restricted |
| External address | always | an internal address, or nothing that uses it |
| BigQuery dataset | an access entry for `allUsers` | none needed otherwise: a Google API call needs an identity |
| Pub/Sub, Secret Manager, KMS, Artifact Registry, Firestore, Spanner | never public in a network sense: a Google API with an identity and a permission; an IAM grant to `allUsers` is the exception | a grant that names principals |
| Memorystore, Filestore | never: reachable only inside the authorised network | none needed |
| Firewall rule | an ingress allow from `0.0.0.0/0` or `::/0`; on its own it opens nothing unless something listens | a specific source |

Cloud Armor on a backend service and anything whose exposure is `private` stop the `reach` walk, except a VM or a
Cloud Run service that still receives what a load balancer forwards. Reach follows forwarding rule, proxy, URL map,
backend service and network endpoint group to the service, because each names the next.

## The six pillars

The Google Cloud Well-Architected Framework has six pillars [high]. Every review check in `gcp.json` names one, spelled
as Google spells it.

| Pillar | Asks | Hits usually from |
|---|---|---|
| Security, privacy, and compliance | Is the data and access protected? | public IPs and grants to `allUsers`, secrets in environment variables, basic roles, keys, old TLS |
| Reliability | Does it survive a fault, and how fast does it recover? | zonal Cloud SQL or GKE, no backups, Basic tier caches, no dead-letter topic |
| Operational excellence | Can the team see and change it safely? | no flow logs, no load balancer logs, short log retention, unpinned images, mutable tags |
| Performance optimization | Does it scale to its load? | previous-generation machine families, groups with no autoscaler |
| Cost optimization | Is anything paid for and not needed? | images never cleaned up, external addresses nothing uses |
| Sustainability | Does it use only what it needs? | buckets with no lifecycle, x86 where Arm works |

A check's pillar is a starting point. The review may move a finding to a different pillar if that is what it costs.

## A read-only export

Only after the user's yes. Say which project would be read and that it lists resources and their names, types and
locations, not their settings or secrets. Then run one of these yourself and save the JSON. Do not run anything that
changes something. Do not log in for the user: if `gcloud config get-value account` prints nothing, say so and stop.
It needs the Cloud Asset API enabled and the Cloud Asset Viewer role [med].

```bash
gcloud config get-value account
gcloud asset search-all-resources --scope=projects/PROJECT_ID --format=json > EXPORT.json
```

Or the asset listing, which has no location field (the location comes from each name):

```bash
gcloud asset list --project=PROJECT_ID --format=json > EXPORT.json
```

`--compare` and `--from-export` read both shapes. A row's name is the last part of its full resource name, and its
project and region come from the name too. Rows Google creates on its own (the project, enabled APIs, the default
network, boot disks, Cloud Run revisions, the `_Default` log bucket) are ignored, with the reason, and so are service
accounts and alert policies, which an export names by a number. IAM grants, bucket ACLs, Cloud NAT and secret versions
are not compared: `gcp.json` lists them.

Never read Terraform state, `gcloud secrets versions access` or a service account key: those carry the values the code
hid.

## Price list

`cloud_prices.py --online` asks the Cloud Billing Catalog API v1 [high]:
`https://cloudbilling.googleapis.com/v1/services` for the services, then
`https://cloudbilling.googleapis.com/v1/services/SERVICE_ID/skus`, page by page (5,000 SKUs a page, at most 30 pages a
service, all within `--max-download-seconds`). It needs an API key: unlike the Azure and AWS lists, this one is not open.

- The key is read from `GOOGLE_CLOUD_PRICING_API_KEY`. Make it in any Google Cloud project with the Cloud Billing API
  enabled, and restrict it to that API; it reads public prices only and costs nothing [med: the API has a request
  quota]. The script sends it in the `X-Goog-Api-Key` header, never in a URL, and never prints it.
- Without the key, every Google Cloud item comes back as `no_key`, with no price and no call made. Say so on the page
  and price from a saved table instead; never fill the gap from memory.
- A refused key is `key_refused`; a list longer than the page limit is `too_large`; a slow one is `too_slow`.
- `tables` in the output holds the rows behind the priced items as a dated table: save it, and the next run, with or
  without a key, uses it with `--prices`.

How an item matches: `service` is the service's display name (`Cloud Run`) or its id; `meter` is the SKU's description;
`sku` is the SKU id, which pins one row; `product` is the resource family (`Compute`, `Storage`, `Network`,
`ApplicationServices`); `unit` is the SKU's usage unit (`h`, `s`, `GiBy.mo`, `GiBy.s`, `count`). Only on-demand prices are
read. A SKU that serves several regions gives a row per region; a global one has the region `global`, so set `region`
on that item. The free tier is the first tier at price 0, and the total counts it: it is shared by the whole billing
account, so say so on the page when it matters [med]. Prices are in the bill's currency (`currencyCode`).

The descriptions below are the shape to look for [med: not checked against the live list, which needs a key]. Run once
with `--online`, read what comes back as `ambiguous`, and copy the exact `meter` or the `sku` id into the bill.

| What | service | meter (description) | unit | quantity |
|---|---|---|---|---|
| Cloud Run, CPU | Cloud Run | `CPU Allocation Time (tier 1)` (tier by region) | s | vCPU-seconds a month |
| Cloud Run, memory | Cloud Run | `Memory Allocation Time (tier 1)` | GiBy.s | GiB-seconds a month |
| Cloud Run, requests | Cloud Run | `Requests` | count | requests a month |
| Cloud SQL, vCPU | Cloud SQL | `Cloud SQL for PostgreSQL: Zonal - vCPU in Belgium`, or `Regional - vCPU` for high availability | h | vCPU × 730 |
| Cloud SQL, memory | Cloud SQL | `Cloud SQL for PostgreSQL: Zonal - RAM in Belgium` | GiBy.h | GiB × 730 |
| Cloud SQL, storage | Cloud SQL | `Cloud SQL for PostgreSQL: Zonal - Standard storage in Belgium` | GiBy.mo | GB |
| Cloud Storage, Standard | Cloud Storage | `Standard Storage Belgium`, or the multi-region's | GiBy.mo | GB |
| VM, E2 core | Compute Engine | `E2 Instance Core running in Belgium` | h | vCPU × 730 × VMs |
| VM, E2 memory | Compute Engine | `E2 Instance Ram running in Belgium` | GiBy.h | GiB × 730 × VMs |
| Load balancer rule | Compute Engine or Networking | the forwarding rule SKU of the load balancer type | h | 730 × rules |
| Load balancer data | Compute Engine or Networking | the data processed SKU of the load balancer type | GiBy | GB a month |
| Cloud NAT | Compute Engine or Networking | the NAT gateway uptime and data processed SKUs | h, GiBy | 730; GB a month |
| Memorystore for Redis | Cloud Memorystore for Redis | the capacity SKU of the tier and size in the region | GiBy.h | GB × 730 |
| Secret Manager | Secret Manager | `Secret version replica storage`, `Access operations` | mo, count | versions × replicas; accesses |
| Pub/Sub | Cloud Pub/Sub | `Message Delivery Basic` | TiBy | TiB a month |
| Cloud Logging | Cloud Logging | `Log Volume` | GiBy | GB a month above the free allotment |
| Internet egress | Compute Engine or Networking | the egress SKU from the region's area to the internet | GiBy | GB a month |

A description names the region by its place (`in Belgium` is `europe-west1`), so a wrong region shows up as
`not_found`, not as a wrong price.
