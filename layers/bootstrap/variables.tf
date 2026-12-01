# azs gives a layer the inputs it declares. azs/inputs.py lists what it can give.

variable "tenant" {
  description = "The tenant being deployed."
  type        = object({ name = string, tenantId = string })
  nullable    = false
}

variable "state" {
  description = "Where every other layer keeps its state."
  nullable    = false

  type = object({
    subscriptionId = string
    resourceGroup  = string
    storageAccount = string
    container      = string
  })
}

variable "tags" {
  description = "Tags for everything this layer creates."
  type        = map(string)
  default     = {}
  nullable    = false
}
