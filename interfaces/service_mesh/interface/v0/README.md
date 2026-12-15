# service_mesh

## Behavior

Keywords are as in RFC 2119.

### Provider

- MUST write `labels` and `mesh_type` to its app data from the leader unit, in every `service_mesh` relation, and SHOULD do so when the relation is created.
- MUST set `labels` to the labels that a pod needs to be on the mesh. MAY leave them empty when the requirer needs no labels of its own, for example because the requirer's whole model is already on the mesh.
- MUST update its app data in every relation when the labels change.
- MUST read the policies from the app data of every requirer, treat a missing `policies` value as no policies, and configure the mesh to allow the traffic that each policy describes, from the source application to the target.
- SHOULD NOT create a `unit` policy whose endpoints set `hosts`, `methods` or `paths`, since those can't be enforced for traffic straight to units.
- SHOULD update the mesh configuration when a requirer's policies change, and SHOULD remove a requirer's policies when the relation with it is removed.

### Requirer

- SHOULD set `limit: 1` on its endpoint, since a charm can only be on one mesh.
- MUST write all of its policies as a single list in `policies`, from the leader unit, replacing the list it wrote before.
- SHOULD write one policy for each application related to it on an endpoint that it wants the mesh to allow traffic from, with that application as the source and itself as the target. SHOULD write the policies when the `service_mesh` relation is created, when a relation on one of those endpoints is created or removed, and when the charm is upgraded.
- For an application related over a cross-model relation, SHOULD take the source application name and model from the [`cross_model_mesh`](../../../cross_model_mesh/interface/v0/README.md) relation with it, and SHOULD update its policies when that data changes, since the name of a remote application in the requirer's model isn't its real name.
- In an `app` policy, MUST set `target_app_name` or `target_service`, and MUST NOT set `target_selector_labels`.
- In a `unit` policy, MUST NOT set `target_service`, MUST NOT set both `target_app_name` and `target_selector_labels`, and MUST only set `ports` in its endpoints.
- SHOULD apply the provider's `labels` to its pods and Kubernetes service, and SHOULD remove them when the relation is removed.
- MAY use `mesh_type` to choose how to configure any policies that it manages itself, such as policies between its own units or workloads.
