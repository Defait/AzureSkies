from azs.tenant import load
from support import ACCESS, AGENTS, CONTRACT, FULL_EXAMPLE, GATEWAY, TENANT, TenantCase
from test_validate import remove, set_value

MANAGEMENT = "platform/management.yaml"
CONNECTIVITY = "platform/connectivity.yaml"
GOVERNANCE = "platform/governance.yaml"


class FullCase(TenantCase):
    example = FULL_EXAMPLE


class Platform(FullCase):
    def test_the_example_is_valid_without_warnings(self):
        tenant = load(self.root)
        self.assertEqual((tenant.errors, tenant.warnings), ([], []))
        self.assertEqual(len(tenant.platform), 3)

    def test_a_misnamed_platform_file_is_not_silently_ignored(self):
        self.write("platform/conectivity.yaml", "kind: PlatformConnectivity\n")
        self.assert_error("platform/conectivity.yaml", "", "no layer reads this file")

    def test_platform_files_have_schemas(self):
        self.edit(GOVERNANCE, set_value("parentManagementGroupId", value="root"))
        self.assert_error(GOVERNANCE, "parentManagementGroupId", "management group resource ID")

    def test_platform_regions_must_be_tenant_regions(self):
        self.edit(MANAGEMENT, set_value("region", value="uksouth"))
        self.assert_error(MANAGEMENT, "region", TENANT)
        self.edit(CONNECTIVITY, set_value("hubs", "uksouth", value={"addressSpace": "10.1.0.0/16", "firewallSku": "Basic"}))
        self.assert_error(CONNECTIVITY, "hubs.uksouth", TENANT)

    def test_hubs_must_not_overlap(self):
        self.edit(TENANT, set_value("regions", value=["swedencentral", "uksouth"]))
        self.edit(CONNECTIVITY, set_value("hubs", "uksouth", value={"addressSpace": "10.0.8.0/24", "firewallSku": "Basic"}))
        self.assert_error(CONNECTIVITY, "hubs.uksouth.addressSpace", "overlaps the swedencentral hub")

    def test_a_landing_zone_must_not_overlap_our_hub(self):
        self.edit(CONTRACT, remove("reservedAddressSpaces"))
        self.edit(GATEWAY, set_value("network", "addressSpace", value="10.0.4.0/22"))
        self.assert_error(GATEWAY, "network.addressSpace", "overlaps the swedencentral hub")

    def test_before_publishing_a_missing_contract_is_only_a_warning(self):
        (self.root / CONTRACT).unlink()
        tenant = load(self.root)
        self.assertTrue(tenant.ok, [str(e) for e in tenant.errors])
        self.assertEqual([w.file for w in tenant.warnings], [CONTRACT])

    def test_before_publishing_regions_are_checked_against_our_hubs(self):
        (self.root / CONTRACT).unlink()
        self.edit(TENANT, set_value("regions", value=["swedencentral", "uksouth"]))
        self.edit(GATEWAY, set_value("region", value="uksouth"))
        self.assert_error(GATEWAY, "region", "no hub in platform/connectivity.yaml")

    def test_state_settings_are_required(self):
        self.edit(TENANT, remove("state"))
        self.assert_error(TENANT, "state", "is required")


class AccessContracts(FullCase):
    def test_gateway_and_consumer_must_exist(self):
        self.edit(ACCESS, set_value("gateway", value="nope"))
        self.edit(ACCESS, set_value("consumer", value="missing"))
        self.assert_error(ACCESS, "gateway", "no landing zone 'nope'")
        self.assert_error(ACCESS, "consumer", "no landing zone 'missing'")

    def test_gateway_must_be_a_gateway(self):
        self.edit(ACCESS, set_value("gateway", value="agents-orders-prod"))
        self.edit(ACCESS, set_value("consumer", value="ai-gateway-prod"))
        self.assert_error(ACCESS, "gateway", "ai-gateway blueprint")

    def test_the_gateway_cannot_consume_itself(self):
        self.edit(ACCESS, set_value("consumer", value="ai-gateway-prod"))
        self.assert_error(ACCESS, "consumer", "gateway itself")

    def test_mixing_environments_is_a_warning(self):
        self.edit(AGENTS, set_value("environment", value="dev"))
        tenant = load(self.root)
        self.assertTrue(tenant.ok)
        self.assertIn("dev consumer", tenant.warnings[0].message)

    def test_name_must_match_the_file(self):
        self.edit(ACCESS, set_value("name", value="other"))
        self.assert_error(ACCESS, "name", "file name")

    def test_a_file_nothing_reads_is_refused(self):
        self.write("ai/gateway.yaml", "kind: AiGateway\n")
        self.assert_error("ai/gateway.yaml", "", "nothing reads this file")

    def test_a_region_specific_zone_is_asked_for_by_region(self):
        self.edit(CONTRACT, remove("privateDns", "resourceGroupId"))
        self.assert_error(AGENTS, "workloads[0].blueprint", "privatelink.swedencentral.azurecontainerapps.io")
