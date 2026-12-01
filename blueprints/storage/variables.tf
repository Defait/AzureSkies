# Inputs azs provides. A blueprint declares the ones it uses, out of: tenant,
# platform_contract, landing_zone, workload, tags.

variable "landing_zone" {
  description = "The landing zone this is deployed into."
  nullable    = false

  type = object({
    name        = string
    environment = string
    region      = string
  })
}

variable "workload" {
  description = "This workload's name within its landing zone, and its blueprint."
  type        = object({ name = string, blueprint = string })
  nullable    = false
}

variable "tags" {
  description = "Tags for everything this creates."
  type        = map(string)
  default     = {}
  nullable    = false
}

# Settings. Every other variable is one, set under `settings:` in the landing zone file.

variable "replication" {
  description = "How copies of the data are spread: LRS, ZRS, GRS or GZRS."
  type        = string
  default     = "ZRS"
  nullable    = false

  validation {
    condition     = contains(["LRS", "ZRS", "GRS", "GZRS"], var.replication)
    error_message = "replication must be LRS, ZRS, GRS or GZRS."
  }
}

variable "containers" {
  description = "Blob containers to create."
  type        = set(string)
  default     = []
  nullable    = false
}
