# azs gives a layer the inputs it declares. azs/inputs.py lists what it can give.

variable "tenant" {
  description = "The tenant being deployed."
  type        = object({ name = string, tenantId = string })
  nullable    = false
}

variable "config" {
  description = "platform/management.yaml from the tenant repository."
  nullable    = false

  type = object({
    subscriptionId   = string
    region           = string
    logRetentionDays = optional(number)
  })
}

variable "tags" {
  description = "Tags for everything this layer creates."
  type        = map(string)
  default     = {}
  nullable    = false
}
