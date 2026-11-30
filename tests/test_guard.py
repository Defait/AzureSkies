import unittest

from azs.guard import check_plan, load_protected


def change(address, type_, actions, before=None, mode="managed"):
    return {"address": address, "type": type_, "mode": mode, "change": {"actions": actions, "before": before}}


def plan(*changes, **extra):
    return {"format_version": "1.2", "planned_values": {}, "resource_changes": list(changes), **extra}


class Guard(unittest.TestCase):
    def test_counts(self):
        verdict = check_plan(
            plan(
                change("a", "random_id", ["create"]),
                change("b", "random_id", ["update"]),
                change("c", "random_id", ["delete"]),
                change("d", "random_id", ["delete", "create"]),
                change("e", "random_id", ["create", "delete"]),
                change("f", "random_id", ["no-op"]),
                change("g", "random_id", ["read"], mode="data"),
                change("h", "random_id", ["forget"]),
            )
        )
        self.assertEqual(verdict.counts, {"create": 1, "update": 1, "replace": 2, "delete": 1})
        self.assertTrue(verdict.ok)

    def test_deleting_or_replacing_a_protected_resource_is_blocked(self):
        verdict = check_plan(
            plan(
                change("net", "azurerm_virtual_network", ["delete"]),
                change("kv", "azurerm_key_vault", ["delete", "create"]),
                change("law", "azurerm_log_analytics_workspace", ["update"]),
            )
        )
        self.assertEqual(verdict.blocked, ["net", "kv"])
        self.assertFalse(verdict.ok)

    def test_azapi_resources_are_judged_by_their_azure_type(self):
        verdict = check_plan(
            plan(
                change("vnet", "azapi_resource", ["delete"], {"type": "microsoft.network/virtualNetworks@2024-05-01"}),
                change("subnet", "azapi_resource", ["delete"], {"type": "Microsoft.Network/virtualNetworks/subnets@2024-05-01"}),
            )
        )
        self.assertEqual(verdict.blocked, ["vnet"])

    def test_forgetting_a_resource_leaves_it_in_azure(self):
        self.assertTrue(check_plan(plan(change("net", "azurerm_virtual_network", ["forget"]))).ok)

    def test_an_allowed_address_passes_and_is_reported(self):
        verdict = check_plan(plan(change("net", "azurerm_virtual_network", ["delete"])), allow=["net"])
        self.assertEqual((verdict.ok, verdict.allowed), (True, ["net"]))

    def test_a_plan_without_changes_passes(self):
        self.assertTrue(check_plan({"format_version": "1.2", "planned_values": {}}).ok)

    def test_anything_but_a_plan_is_refused(self):
        for wrong in ({}, [], {"format_version": "1.0", "values": {}}, plan(errored=True)):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                check_plan(wrong)

    def test_the_shipped_list_loads(self):
        protected = load_protected()
        self.assertIn("azurerm_virtual_network", protected["terraform"])
        self.assertIn("microsoft.network/virtualnetworks", protected["arm"])
