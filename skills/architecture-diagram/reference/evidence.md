# Discovery and verification

Run `python3 scripts/evidence.py` from this skill directory. Commands write JSON to stdout. Keep reports in the project workspace, outside the skill and public web root. Each step is independently optional.

## Discover from source

```sh
python3 scripts/evidence.py discover /path/to/repo HEAD Dockerfile app.py infra/app.bicep > candidates.json
```

Provide a revision and specific repo-relative files. The helper uses that Git tree without executing project code. It finds literal route declarations, exported ports, simple Compose service keys, Kubernetes resource kinds and Bicep or Terraform resource declarations. It returns file and line references and flags oversized inputs. Check matches against code at the recorded commit, including related configuration. Dynamic routes, runtime overrides, connections and ownership need human or agent review. Do not infer reachability or usage from a declaration.

## Compare an inventory

Add a top-level `"environment":"test"` and, on each selected node, e.g. `"expect":{"port":8000,"image":"registry.example/app:2"}`. Use scalars. Supply a time-stamped JSON export from the intended environment, keyed by model node ID.

```json
{"asOf":"2026-01-01T01:00:00Z","environment":"test","resources":{"api":{"port":8000,"image":"registry.example/app:2"}}}
```

```sh
python3 scripts/evidence.py verify model.json inventory.json > checks.json
```

Exit 0 means every declared field matched, 2 means drift or missing evidence, 1 means invalid input. Fields without expectations are outside the check. A snapshot does not prove live behavior. Include the export time, service and fields checked. A new environment needs its own export.

Where authorized, for Azure Container Apps only, supply `"azure":{"kind":"containerApps","name":"example-api"}` or kind `jobs` on each selected node. The following uses an existing Azure CLI sign-in. Pass the actual subscription and resource group. Check that they belong to the model's environment. The helper reads the first container image and selected configuration fields. It does not change defaults, request keys, mutate resources, or test endpoints.

```sh
python3 scripts/evidence.py azure model.json --subscription NAME --group GROUP > inventory.json
```

## Show changes

```sh
python3 scripts/evidence.py diff older.json current.json > changes.json
```

This compares two validated models using stable IDs for objects. Inspect the result, remove sensitive or irrelevant items and put the desired list into the current model's optional `changes` field. Each item has `item, before, after`. Array order for unkeyed lists matters. For releases, compare the two source snapshots as well. A model diff cannot detect changes absent from both models.
