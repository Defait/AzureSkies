# azs gives a layer the inputs it declares. azs/inputs.py lists what it can give.

variable "tenant" {
  description = "The tenant being deployed."
  type        = object({ name = string, tenantId = string })
  nullable    = false
}

variable "access_contract" {
  description = "ai/access-contracts/<name>.yaml from the tenant repository."
  nullable    = false

  type = object({
    name     = string
    gateway  = string
    consumer = string
    models   = list(string)
  })
}

variable "tags" {
  description = "Tags for everything this layer creates."
  type        = map(string)
  default     = {}
  nullable    = false
}
