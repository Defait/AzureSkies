# Inputs azs provides. A blueprint declares the ones it uses, out of: tenant,
# platform_contract, landing_zone, workload, tags.

variable "landing_zone" {
  description = "The landing zone this is deployed into."
  type        = any
  nullable    = false
}

variable "platform_contract" {
  description = "The platform contract, for the hub and the shared services."
  type        = any
  nullable    = false
}

variable "tags" {
  description = "Tags for everything this creates."
  type        = map(string)
  default     = {}
  nullable    = false
}

# Settings, set under `settings:` in the landing zone file.

variable "plan_sku" {
  description = "Size of the hosting plan. It has no default, so every landing zone must choose."
  type        = string
  nullable    = false
}

variable "always_on" {
  description = "Keep the API loaded when idle."
  type        = bool
  default     = true
  nullable    = false
}
