# azs gives a layer the inputs it declares. azs/inputs.py lists what it can give.

variable "tenant" {
  description = "The tenant being deployed."
  type        = object({ name = string, tenantId = string })
  nullable    = false
}

variable "config" {
  description = "platform/governance.yaml from the tenant repository."
  nullable    = false

  type = object({
    parentManagementGroupId = string
    prefix                  = string
  })
}

variable "tags" {
  description = "Tags for everything this layer creates."
  type        = map(string)
  default     = {}
  nullable    = false
}
