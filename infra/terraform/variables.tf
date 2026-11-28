variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region"
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "digital-wine-cellar-backend"
}

variable "container_image" {
  description = "Container image URL (Artifact Registry, GCR or Docker Hub)"
  type        = string
}

variable "allow_unauthenticated" {
  description = "Allow public access to the Cloud Run service"
  type        = bool
  default     = true
}

variable "container_port" {
  description = "Container listening port"
  type        = number
  default     = 8080
}

variable "sheets_credentials_secret_id" {
  description = "Secret Manager secret holding the Sheets Service Account JSON"
  type        = string
  default     = "sheets-credentials"
}

variable "gemini_api_key_secret_id" {
  description = "Secret Manager secret holding the Gemini API key"
  type        = string
  default     = "gemini-api-key"
}

variable "secrets_mount_path" {
  description = "Directory where secret files are mounted inside the container"
  type        = string
  default     = "/secrets"
}

variable "labels_bucket_name" {
  description = "Globally unique GCS bucket for label photos"
  type        = string
}

variable "sheets_service_account_email" {
  description = "client_email from credentials.json: signs photo URLs and reads the sheet"
  type        = string
}

variable "max_instances" {
  description = "Upper bound on Cloud Run instances; keep at 1 so the in-memory rate limits stay exact"
  type        = number
  default     = 1
}

variable "keep_warm_schedule" {
  description = "Cron for the /health ping that keeps the backend warm; empty disables it"
  type        = string
  default     = "*/10 19-23 * * *"
}

variable "keep_warm_time_zone" {
  description = "Time zone for keep_warm_schedule"
  type        = string
  default     = "America/Argentina/Buenos_Aires"
}

variable "artifact_repository" {
  description = "Artifact Registry repo where CI publishes the backend image"
  type        = string
  default     = "digital-wine-cellar"
}

variable "app_token_secret_id" {
  description = "Secret Manager id for the shared app token"
  type        = string
  default     = "app-token"
}

variable "session_secret_id" {
  description = "Secret Manager id for the key that signs login sessions"
  type        = string
  default     = "session-secret"
}

variable "google_client_id" {
  description = "OAuth client id for Sign in with Google; empty keeps the login off"
  type        = string
  default     = ""
}

variable "allowed_emails" {
  description = "Google accounts allowed into the cellar"
  type        = list(string)
  default     = []

  validation {
    condition     = var.google_client_id == "" || length(var.allowed_emails) > 0
    error_message = "With google_client_id set, allowed_emails cannot be empty."
  }
}

variable "environment_variables" {
  description = "Plain environment variables for Cloud Run"
  type        = map(string)
  default     = {}
}

variable "github_repository" {
  description = "owner/repo allowed to deploy through Workload Identity Federation"
  type        = string
}

variable "github_pool_id" {
  description = "Workload Identity Pool id"
  type        = string
  default     = "github-actions"
}

variable "github_provider_id" {
  description = "Workload Identity Pool provider id"
  type        = string
  default     = "github-oidc"
}

variable "backend_service_account_id" {
  description = "Account id of the runtime SA; the Sheet is shared with this identity, so changing it breaks access"
  type        = string
  default     = "wine-cellar"
}

variable "deployer_service_account_id" {
  description = "Account id of the CI deployer SA (max 30 chars)"
  type        = string
  default     = "wine-cellar-deployer"
}

variable "tfstate_bucket_name" {
  description = "Globally unique bucket that stores the Terraform state"
  type        = string
}
