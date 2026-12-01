# {{name}}: Azure tenant configuration

This repository is configuration, plus any blueprints of its own in `blueprints/`. The code that acts on it is the AzureSkies framework, checked out in `.azureskies/` at the version in `tenant.yaml`. Set up once:

```
git clone --branch v{{frameworkVersion}} https://github.com/{{frameworkRepository}} .azureskies
python -m pip install -e .azureskies
```

## Changing anything

1. Edit the YAML. The shape of each file is in `.azureskies/schemas/`, complete examples in `.azureskies/examples/`.
2. Run `azs validate --json` until `errors` is empty. Each error names its file and field.
3. Run `azs runs` to see what the change adds. A `skeleton` run deploys nothing yet: say so when you report.
4. Open a pull request. The pipeline plans it.

To put resources into a landing zone, list a blueprint under its `workloads:`. `azs blueprints` shows the blueprints and their settings. When none fits, write one in `blueprints/` (see its README) instead of asking for a new field: the schemas reject fields they do not know.

## Boundaries

- A value you cannot read from this repository or from Azure stays `REPLACE_ME`: ask the user for it. A plausible-looking ID does more harm than a missing one.
- Azure changes through the `apply` workflow, started by a person. From this machine, run read-only commands.
- Deleting a configuration file leaves its Azure resources running. Raise removal with the user.
