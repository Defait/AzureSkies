# azs gives a layer the inputs it declares. azs/inputs.py lists what it can give.

variable "platform_contract" {
  description = "The platform contract. modules/platform-contract checks it."
  type        = any
  nullable    = false
}

variable "landing_zone" {
  description = "One landing zone, as configured in the tenant repository."
  nullable    = false

  type = object({
    name            = string
    environment     = string
    region          = string
    managementGroup = string
    subscription = object({
      existingId = optional(string)
      create     = optional(object({ billingScope = string }))
    })
    network = object({ addressSpace = string })
    owners  = list(string)
    budget  = optional(object({ monthlyAmount = number, alertEmails = list(string) }))
  })

  validation {
    condition     = (var.landing_zone.subscription.existingId == null) != (var.landing_zone.subscription.create == null)
    error_message = "landing_zone.subscription needs exactly one of existingId or create."
  }
}

variable "required_private_dns_zones" {
  description = "Private DNS zones the landing zone's blueprint needs."
  type        = set(string)
  default     = []
  nullable    = false
}

variable "tags" {
  description = "Tags for everything in the landing zone."
  type        = map(string)
  default     = {}
  nullable    = false
}
