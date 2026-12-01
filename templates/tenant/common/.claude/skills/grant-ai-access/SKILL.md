---
name: grant-ai-access
description: Give a landing zone access to models through the AI gateway. Use when a team, application or agent needs AI access.
---

1. Find the gateway (a landing zone with an `ai-gateway` workload) and the consumer's landing zone. Add a missing one with the `add-landing-zone` skill.
2. Settle with the user which models the consumer needs.
3. Write `ai/access-contracts/<name>.yaml`.

Done when `azs validate` reports no errors and `azs runs` lists `access-contract/<name>`. While that run shows `skeleton`, tell the user that no access has been granted yet.
