# Prepare-for-plugin NVMe / pools design

**Date:** 2026-12-03  
**Status:** Approved for implementation planning  
**Approach:** Separate **Prepare for plugin** job after deploy (Approach 3)  
**Branch note:** `feature/plugin-standalone-lifecycle` is left as-is; this work is a separate feature.

## Goal

After a Ceph cluster is `ready`, let the operator run **Prepare for plugin** so the cluster has gateway groups, NVMeOF orch services, subsystems (with `network-mask` so listeners are created), and replica + EC pools — enough for the vSphere plugin to connect without manual Ceph CLI.

## Why not full CEPHCI deploy

Lab **Deploy** stays on the existing SSH/`lab_plan` path (govc → bootstrap → OSDs). CEPHCI is not used for that bootstrap. For prepare-plugin, we **reuse CEPHCI-shaped helpers and command patterns** (especially `get_network_mask` and `subsystem add … --network-mask`) ported into the backend — we do **not** invoke `run.py` for this job.

## Flow split

### 1. Deploy (unchanged responsibility)

Bring Ceph up as today. Do **not** collect gateway-group / subsystem / pool counts on the deploy dialog. Plugin-ready layout is not this step’s job.

### 2. Prepare for plugin (new)

On a **ready** cluster, **Prepare for plugin** opens a form and runs a background job.

**Form fields**

| Field | Behavior |
| --- | --- |
| Gateway group count | Integer ≥ 1 |
| Gateways per group | Integer ≥ 1; each group’s VM multi-select must have exactly this many VMs |
| Subsystems per gateway group | Integer ≥ 1 |
| Replica pool count | Integer ≥ 0 |
| EC pool count | Integer ≥ 0 |
| Per-group VM multi-select | Explicit assignment; no VM in two groups |
| `network_mask` | Optional CIDR override; if empty, auto-derive from selected gateway IPs (CEPHCI `get_network_mask` logic) |

**Applies to all topologies** (`standalone`, `mirrored`, `cg_mirrored`, `stretch`), including mirrored topologies that currently skip NVMeOF during deploy.

## API

`POST /api/clusters/{id}/prepare-plugin`

```json
{
  "gateway_group_count": 1,
  "gateways_per_group": 2,
  "subsystems_per_group": 1,
  "replica_pool_count": 1,
  "ec_pool_count": 1,
  "network_mask": null,
  "groups": [
    { "index": 1, "vm_ids": ["...", "..."] }
  ]
}
```

**Validation**

- Cluster `deployment_status == ready`
- `len(groups) == gateway_group_count`
- Each group has exactly `gateways_per_group` distinct `vm_ids`
- No duplicate VM across groups
- VMs belong to the cluster’s inventory
- If `network_mask` is null/empty and mask cannot be derived → 400 / job fail with clear message

Job progress and logs stream similarly to deploy.

## Naming (fixed prefixes + index)

| Resource | Pattern |
| --- | --- |
| Gateway groups | `gw_group1` … `gw_groupN`; for **stretch**, first two groups prefer `site-a` / `site-b` when that topology applies |
| Subsystem NQN | `nqn.2016-06.io.spdk:subsystem{g}_{s}` (group index, subsystem index within group) |
| Replica pools | `replica_pool_1` … |
| EC pools | `ec_pool_1` … |
| EC profile | `ec_4_2` (k=4, m=2), created once if missing |

## Commands (SSH on admin)

Order of operations:

1. **Pools**
   - Create each replica pool; `ceph osd pool application enable … rbd`; `rbd pool init`
   - Ensure erasure profile `ec_4_2`; create each EC pool with that profile; enable rbd / init as appropriate for EC+RBD in this lab
2. **NVMeOF orch (per gateway group)**  
   ```bash
   ceph orch apply nvmeof --group <group_name> --placement '<comma-separated hostnames>'
   ```  
   **Do not pass `--pool`.** The nvmeof service uses Ceph’s default pool for deployment.
3. **Wait** for nvmeof daemons on the placed hosts.
4. **Subsystems (per group × subsystems_per_group)**  
   ```bash
   ceph nvmeof subsystem add --subsystem <nqn> --max-namespaces 32 ... --network-mask <mask>
   ```  
   Mask = request override or auto-derived CIDR from gateway IPs. `--network-mask` is what causes listeners to be created for the subsystems (CEPHCI ≥ 20.2.1 behavior).

Idempotent-ish handling for “already exists” where Ceph allows it; still verify end state (groups present, pools listed, subsystems listed).

## Frontend

On **Clusters**, for each ready cluster: **Prepare for plugin** button → dialog with counts, optional mask, and per-group VM multi-select from that cluster’s VMs. Show job status/logs like deploy.

## Error handling

- Reject invalid counts / VM picks before starting the job.
- On mid-job failure: mark prepare failed, keep log; do not mark success.
- Empty derived mask with no override → fail clearly.

## Verification

- Unit: mask derivation, name generation, request validation, command assembly (**assert no `--pool` on `nvmeof` apply**).
- Lab smoke (standalone ready cluster): 1 group × 2 gateways × 1 subsystem × 1 replica + 1 EC; confirm plugin discovery sees replica pools and add-storage can use the group.

## Out of scope

- Collecting these counts on the initial **Deploy** dialog
- Invoking CEPHCI `run.py` for prepare
- Custom EC k/m UI (fixed `ec_4_2` only)
- Per-subsystem manual listener port UI (rely on `--network-mask`)
- Further work on `feature/plugin-standalone-lifecycle` in this feature
