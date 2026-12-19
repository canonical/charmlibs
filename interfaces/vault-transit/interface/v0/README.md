# `vault-transit`

The `vault-transit` interface gives each unit of a charm its own key in Vault's [transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit), and Vault AppRole credentials that can use that key and nothing else, from that unit's network only.
A unit can generate data keys with its key, decrypt them, and rewrap them after the key is rotated, without the key ever leaving Vault. No unit can use another unit's key.

Charms should implement this interface with the [`charmlibs-interfaces-vault-transit`](https://pypi.org/project/charmlibs-interfaces-vault-transit) library.

## Direction

```mermaid
flowchart TD
    Requirer -- mount_suffix, nonce, egress_subnets --> Provider
    Provider -- vault_url, ca_certificate, mount_path, transit_key_names, approle_juju_secret_ids --> Requirer
```

## Behavior

Both the requirer and the provider must meet these criteria to be compatible with the interface.

### Provider

- Is expected to write relation data and manage Vault only from its leader unit, and never to write to its unit databag.
- Is expected to do nothing for a relation until the requirer has published `mount_suffix`.
- Is expected to use one transit mount per requirer application, at `charm-<app>-<mount_suffix>`, where `<app>` is the requirer application's name as the provider sees it. The provider enables a `transit` secrets engine there if nothing is mounted at that path, uses an existing `transit` mount as it is, and never uses or replaces a mount of any other type.
- Is expected, for each requirer unit that has published a `nonce` and at least one egress subnet, to:
  - create a transit key for that unit only, named after the unit's name as the provider sees it, with `/` replaced by `-` (for example `transit-requirer-0`). Removing the relation and adding it again gives each unit its key back.
  - create the key as `aes256-gcm96`, with `exportable`, `allow_plaintext_backup` and `deletion_allowed` all false, and use it as it is if it already exists.
  - create a policy for that unit only, granting exactly these capabilities on that unit's key, and no others:

    ```text
    path "<mount_path>/datakey/plaintext/<key>" { capabilities = ["update"] }
    path "<mount_path>/decrypt/<key>"           { capabilities = ["update"] }
    path "<mount_path>/rewrap/<key>"            { capabilities = ["update"] }
    ```

  - create an AppRole for that unit only, in the AppRole auth method mounted at `approle`, with only that policy. Both its secret IDs and its tokens are bound to the unit's egress subnets, its tokens can't be renewed for longer than 1 hour in total, and its secret IDs expire after a limited time.
  - store the AppRole's role ID and a secret ID in a Juju secret owned by the provider application, with one secret per unit, granted to that unit only.
  - publish the key's name in `transit_key_names` and the secret's URI in `approle_juju_secret_ids`, both under the unit's `nonce`. The `nonce` is only used to find the unit's entries; Vault resources are named from the unit's name as the provider sees it. Units that publish the same `nonce` get no credentials.
- Is expected, when a unit's egress subnets change, to rebind its AppRole and publish a new secret ID as a new revision of the same Juju secret.
- Is expected to publish a new secret ID, as a new revision of the same Juju secret, before the current one expires. The previous secret ID stays valid until it expires.
- Is expected to issue new credentials for a unit whose credentials are no longer valid in Vault, for example after Vault is restored from a snapshot.
- Is expected, when a unit leaves the relation, to delete its AppRole and policy, revoke the tokens issued to it, and remove its Juju secret and its entries in `transit_key_names` and `approle_juju_secret_ids`. When the relation is removed, the same applies to every unit.
- Is expected to publish `vault_url`, `ca_certificate` and `mount_path` only once the mount exists, and a unit's entries only once its key, policy, AppRole and Juju secret exist.

### Requirer

- Is expected to publish `mount_suffix` from its leader unit. A suffix is 1 to 32 characters of lowercase letters, digits and `-`, and starts and ends with a letter or digit.
- Is expected to publish, from each unit, a `nonce` that identifies the unit on this relation, and never to change it for the life of the relation. The unit's own name, as the unit sees it (for example `transit-requirer/0`), is recommended. It is unique on the relation, and unlike the name the provider sees, it is the same within a model and across models.
- Is expected to publish, from each unit, the networks that the unit's traffic to Vault comes from, as `egress_subnets`, and to update them when they change. The provider binds the unit's AppRole secret IDs and tokens to these networks, so that its credentials only work from where the unit's traffic comes from, and are useless to anyone who copies them to another host. These are the egress subnets Juju reports for the relation (`network-get --egress-subnets`), plus each of the unit's bind addresses as a single-address network (`/32` or `/128`). On Kubernetes, Juju reports the application's service address, but traffic from a pod comes from the pod's own address. The requirer must never publish a whole subnet that Juju didn't report, because that would let other hosts on the subnet use its credentials.
- Is expected to consider the relation ready for a unit only when `vault_url`, `ca_certificate` and `mount_path` are present, `transit_key_names` and `approle_juju_secret_ids` both have an entry under the unit's `nonce`, and that Juju secret contains both `role-id` and `secret-id`.
- Is expected to verify Vault's TLS certificate with `ca_certificate`.
- Is expected to log in with the AppRole auth method mounted at `approle`, and to use only the key named in its `transit_key_names` entry under `mount_path`, without assuming either name.
- Is expected to pick up new revisions of its Juju secret when they're published, because its credentials can change at any time.
- Is expected to log in again when its token expires, which happens within 1 hour.
- Is expected to handle key rotation: data encrypted with an older key version keeps decrypting until an operator raises the key's `min_decryption_version`, and can be updated to the latest key version with `rewrap`.

## Limitations

- An application that is removed and deployed again under the same name gets the keys of the earlier units with the same numbers. Operators who remove an application for good should delete its keys.
- Across models, the provider sees the requirer application and its units under names that Juju generates, of the form `remote-<id>`, so the mount and the keys are named after those. Juju 3.6 keeps the same generated name for as long as the requirer application exists, but Juju 4 generates a new one for each relation. On Juju 4, removing a cross-model relation and adding it again gives every unit a new key, and recovering data encrypted with the old keys needs an operator.
- When Vault sees the requirer's traffic from a translated address (for example, behind NAT), the operator must give that address to Juju with `juju integrate --via <cidr>`.
- Only symmetric `aes256-gcm96` keys are supported, so signing, verification and other operations that need an asymmetric key aren't available.

## Relation Data

[\[Pydantic Schema\]](./schema.py)

### Requirer

Application databag:

- `mount_suffix` (string): asks for a transit mount named `charm-<app>-<mount_suffix>`.

Unit databag:

- `nonce` (string): identifies the unit on this relation, usually the unit's own name. 1 to 128 letters, digits, `-` and `/`.
- `egress_subnets` (list of objects): the networks the unit's traffic to Vault comes from, sorted and without duplicates. Readers should ignore entries without a `cidr`.
  - `cidr` (string): an IPv4 or IPv6 network in CIDR notation.

### Provider

Application databag:

- `vault_url` (string): the base URL of the Vault server. The scheme must be `https`, and a host is required. The port is optional. User information, a path, a query or a fragment aren't allowed.
- `ca_certificate` (string): one or more PEM-encoded CA certificates to validate Vault's TLS certificate with.
- `mount_path` (string): the path of the requirer application's transit secrets engine mount.
- `transit_key_names` (object): maps each requirer unit's `nonce` to the name of that unit's transit key.
- `approle_juju_secret_ids` (object): maps each requirer unit's `nonce` to the URI of the Juju secret holding that unit's AppRole credentials.

The provider doesn't use its unit databag.

### Juju secret content

Each secret in `approle_juju_secret_ids` contains:

- `role-id`: the AppRole role ID.
- `secret-id`: the AppRole secret ID.

### Example

```yaml
provider:
  app:
    vault_url: https://10.152.183.104:8200
    ca_certificate: |
      -----BEGIN CERTIFICATE-----
      MIIDPzCCAiegAwIBAgIUSV4nLL94rCgtxIHB1kyCDh2SBnkwDQYJKoZIhvcNAQEL
      ...
      -----END CERTIFICATE-----
    mount_path: charm-transit-requirer-disks
    transit_key_names:
      transit-requirer/0: transit-requirer-0
      transit-requirer/1: transit-requirer-1
    approle_juju_secret_ids:
      transit-requirer/0: secret://4f7cc474-a23d-49a2-8b6e-9835c1e08325/d4bq0mf5ts3s70bjg7ng
      transit-requirer/1: secret://4f7cc474-a23d-49a2-8b6e-9835c1e08325/d4bq0mf5ts3s70bjg7o0
  unit: {}
requirer:
  app:
    mount_suffix: disks
  unit:
    transit-requirer/0:
      nonce: transit-requirer/0
      egress_subnets:
        - cidr: 10.0.0.5/32
    transit-requirer/1:
      nonce: transit-requirer/1
      egress_subnets:
        - cidr: 10.0.0.6/32
```
