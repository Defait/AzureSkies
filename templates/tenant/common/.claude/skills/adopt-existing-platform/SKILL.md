---
name: adopt-existing-platform
description: Fill in contracts/platform.yaml for a platform someone else runs. Use when connecting to an existing hub-spoke environment, or when the contract still holds REPLACE_ME.
---

Ask which subscriptions hold the hub, DNS zones and logging, then read them. These commands only read, and need no CLI extensions:

```
az account show
az account management-group list --output table
az network vnet list --subscription <id>
az resource list --subscription <id> --resource-type Microsoft.Network/azureFirewalls
az resource show --ids <firewall-id> --query properties.ipConfigurations[0].properties.privateIPAddress
az network private-dns zone list --subscription <id>
az monitor log-analytics workspace list --subscription <id>
```

- Where there are several candidates, such as two hubs or three workspaces, show them and let the user pick.
- `reservedAddressSpaces` covers the hub, every peered network and on-premises ranges. Azure cannot tell you the on-premises ones, so ask.
- `canWriteToHub` stays `false` until the platform's owner says this repository may change their network.

Done when `azs validate` reports no errors for the contract, and the user has seen each value beside where it came from.
