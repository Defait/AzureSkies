# 08: `azs discover`, platform team requests and agent skills

Status: ready-for-agent
Blocked by: 03

## What

The tooling that lets an agent adopt an existing platform and make routine changes.

## Starting point

Ticket 09 added five skills to the tenant template. `adopt-existing-platform` runs `az` commands by hand until `azs discover` exists. None has been exercised against Azure.

## Done when

- [ ] `azs discover` drafts a platform contract using read-only queries, marking what it could not determine
- [ ] `azs requests` writes the platform team request document from unmet blueprint requirements
- [ ] Skills exist for: add a landing zone, adopt an existing platform, review a plan, upgrade the framework
- [ ] Skills for adding an agent spoke and granting AI access follow once 07 is done
- [ ] Each skill is exercised once against the test tenant or fixtures
