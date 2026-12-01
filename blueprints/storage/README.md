# storage

A storage account reached over private endpoints.

**It creates nothing yet.** It is the first blueprint that holds its own Terraform, and the one to copy when adding another. See [AGENTS.md](../../AGENTS.md#adding-a-blueprint).

| Setting | Default | Meaning |
|---|---|---|
| `replication` | `ZRS` | How copies of the data are spread: `LRS`, `ZRS`, `GRS` or `GZRS` |
| `containers` | none | Blob containers to create |
