from azs.tenant import load
from support import CONTRACT, DEV, PROD, TENANT, TenantCase, write_blueprint


def set_value(*path, value):
    def change(data):
        for key in path[:-1]:
            data = data[key]
        data[path[-1]] = value

    return change


def remove(*path):
    def change(data):
        for key in path[:-1]:
            data = data[key]
        del data[path[-1]]

    return change


class Files(TenantCase):
    def test_the_example_is_valid_without_warnings(self):
        tenant = load(self.root)
        self.assertEqual((tenant.errors, tenant.warnings), ([], []))
        self.assertEqual(len(tenant.landing_zones), 2)

    def test_unknown_field(self):
        self.edit(PROD, set_value("colour", value="blue"))
        self.assert_error(PROD, "colour", "unknown field")

    def test_unknown_nested_field_also_reports_the_missing_one(self):
        self.edit(PROD, set_value("network", value={"adressSpace": "10.20.0.0/24"}))
        self.assert_error(PROD, "network.adressSpace", "unknown field")
        self.assert_error(PROD, "network.addressSpace", "is required")

    def test_unknown_field_in_the_contract(self):
        self.edit(CONTRACT, set_value("regions", "swedencentral", "firewallIp", value="10.0.0.4"))
        self.assert_error(CONTRACT, "regions.swedencentral.firewallIp", "unknown field")

    def test_repeated_key(self):
        text = (self.root / PROD).read_text(encoding="utf-8")
        self.write(PROD, text + "region: uksouth\n")
        self.assert_error(PROD, "", "appears twice")

    def test_broken_yaml_names_the_line(self):
        self.write(PROD, "name: [unclosed\n")
        self.assert_error(PROD, "", "line ")

    def test_byte_order_mark_is_accepted(self):
        text = (self.root / PROD).read_text(encoding="utf-8")
        self.write(PROD, text, encoding="utf-8-sig")
        self.assert_valid()

    def test_missing_tenant_and_contract(self):
        (self.root / TENANT).unlink()
        (self.root / CONTRACT).unlink()
        self.assert_error(TENANT, "", "file not found")
        self.assert_error(CONTRACT, "", "file not found")

    def test_a_landing_zone_that_would_be_skipped_is_refused(self):
        self.write("landing-zones/extra.yml", "name: extra\n")
        self.write("landing-zones/team/nested.yaml", "name: nested\n")
        self.assert_error("landing-zones/extra.yml", "", "<name>.yaml")
        self.assert_error("landing-zones/team/nested.yaml", "", "<name>.yaml")

    def test_no_landing_zones_is_only_a_warning(self):
        (self.root / PROD).unlink()
        (self.root / DEV).unlink()
        tenant = load(self.root)
        self.assertTrue(tenant.ok)
        self.assertEqual([w.file for w in tenant.warnings], ["landing-zones"])


class AddressSpaces(TenantCase):
    def test_overlap_names_the_other_file(self):
        self.edit(DEV, set_value("network", "addressSpace", value="10.20.0.128/25"))
        self.assert_error(PROD, "network.addressSpace", DEV)

    def test_host_bits_set(self):
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.5/24"))
        self.assert_error(PROD, "network.addressSpace", "no host bits")

    def test_netmask_notation(self):
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.0/255.255.255.0"))
        self.assert_error(PROD, "network.addressSpace", "is not an IPv4 address range")

    def test_overlap_with_a_reserved_range(self):
        self.edit(PROD, set_value("network", "addressSpace", value="10.0.8.0/24"))
        self.assert_error(PROD, "network.addressSpace", "reserved in")

    def test_contains_the_egress_next_hop(self):
        self.edit(CONTRACT, remove("reservedAddressSpaces"))
        self.edit(PROD, set_value("network", "addressSpace", value="10.0.0.0/24"))
        self.assert_error(PROD, "network.addressSpace", "egress next hop")


class CrossReferences(TenantCase):
    def test_name_must_match_the_file(self):
        self.edit(PROD, set_value("name", value="orders-production"))
        self.assert_error(PROD, "name", "file name")

    def test_region_not_in_the_tenant_or_the_contract(self):
        self.edit(PROD, set_value("region", value="uksouth"))
        self.assert_error(PROD, "region", TENANT)
        self.assert_error(PROD, "region", "no hub")

    def test_unknown_management_group(self):
        self.edit(PROD, set_value("managementGroup", value="sandbox"))
        self.assert_error(PROD, "managementGroup", "Known: corp, online")

    def test_unknown_blueprint(self):
        self.edit(PROD, set_value("workloads", value=[{"blueprint": "../storage"}]))
        self.assert_error(PROD, "workloads[0].blueprint", "Available: agent-spoke, ai-gateway, orders-api, storage")

    def test_same_existing_subscription_twice(self):
        self.edit(DEV, set_value("subscription", value={"existingId": "00000000-0000-0000-0000-000000000101"}))
        self.assert_error(PROD, "subscription.existingId", DEV)

    def test_subscription_needs_exactly_one_choice(self):
        self.edit(PROD, set_value("subscription", value={}))
        self.assert_error(PROD, "subscription", "Exactly one")
        both = {"existingId": "00000000-0000-0000-0000-000000000101", "create": {"billingScope": "x"}}
        self.edit(PROD, set_value("subscription", value=both))
        self.assert_error(PROD, "subscription", "Exactly one")

    def test_contract_for_another_tenant(self):
        self.edit(CONTRACT, set_value("tenantId", value="00000000-0000-0000-0000-0000000000ff"))
        self.assert_error(CONTRACT, "tenantId", "differs")

    def test_zone_id_filed_under_another_zone(self):
        zone_id = (
            "/subscriptions/s/resourceGroups/r/providers/Microsoft.Network/privateDnsZones/"
            "privatelink.vaultcore.azure.net"
        )
        self.edit(CONTRACT, set_value("privateDns", "zoneIds", value={"privatelink.openai.azure.com": zone_id}))
        self.assert_error(CONTRACT, 'privateDns.zoneIds["privatelink.openai.azure.com"]', "different zone")

    def test_resource_ids_ignore_case(self):
        vnet = "/SUBSCRIPTIONS/s/resourcegroups/r/providers/microsoft.network/virtualnetworks/v"
        self.edit(CONTRACT, set_value("regions", "swedencentral", "hubVnetId", value=vnet))
        self.assert_valid()

    def test_wrong_kind_of_resource_id(self):
        self.edit(CONTRACT, set_value("logAnalyticsWorkspaceId", value="/subscriptions/s/resourceGroups/r"))
        self.assert_error(CONTRACT, "logAnalyticsWorkspaceId", "Log Analytics")

    def test_framework_version_mismatch_is_only_a_warning(self):
        self.edit(TENANT, set_value("frameworkVersion", value="9.0.0"))
        tenant = load(self.root)
        self.assertTrue(tenant.ok)
        self.assertEqual([w.field for w in tenant.warnings], ["frameworkVersion"])


class BlueprintRequirements(TenantCase):
    ZONE = "privatelink.openai.azure.com"

    def setUp(self):
        super().setUp()
        # A stand-in for the framework's blueprints.
        self.blueprints = self.tmp / "framework" / "blueprints"
        write_blueprint(
            self.tmp / "framework", "needy", f"requires:\n  minAddressSpace: /22\n  privateDnsZones: [{self.ZONE}]\n"
        )
        write_blueprint(self.tmp / "framework", "roomy", "requires:\n  minAddressSpace: /22\n")
        (self.root / DEV).unlink()
        self.edit(PROD, set_value("workloads", value=[{"blueprint": "needy"}]))
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.0/22"))

    def test_met_through_the_shared_resource_group(self):
        self.assert_valid(blueprints_dir=self.blueprints)

    def test_network_too_small(self):
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.0/23"))
        self.assert_error(PROD, "network.addressSpace", "needs /22", blueprints_dir=self.blueprints)

    def test_dns_zone_not_provided(self):
        self.edit(CONTRACT, remove("privateDns", "resourceGroupId"))
        self.assert_error(PROD, "workloads[0].blueprint", self.ZONE, blueprints_dir=self.blueprints)

    def test_dns_zone_listed_individually(self):
        self.edit(CONTRACT, remove("privateDns", "resourceGroupId"))
        zone_id = f"/subscriptions/s/resourceGroups/r/providers/Microsoft.Network/privateDnsZones/{self.ZONE}"
        self.edit(CONTRACT, set_value("privateDns", "zoneIds", value={self.ZONE: zone_id}))
        self.assert_valid(blueprints_dir=self.blueprints)

    def test_workloads_need_room_together(self):
        self.edit(PROD, set_value("workloads", value=[{"blueprint": "needy"}, {"blueprint": "roomy"}]))
        self.assert_error(
            PROD,
            "network.addressSpace",
            "/22 is too small: blueprint 'needy' needs /22, blueprint 'roomy' needs /22",
            blueprints_dir=self.blueprints,
        )
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.0/21"))
        self.assert_valid(blueprints_dir=self.blueprints)

    def test_an_empty_landing_zone_has_a_smallest_network(self):
        self.edit(PROD, remove("workloads"))
        self.edit(PROD, set_value("network", "addressSpace", value="10.20.0.0/29"))
        self.assert_error(PROD, "network.addressSpace", "a landing zone needs /28")
