apps = {
  invoice-extraction-service = {
    bucket_suffix    = "invoices"
    read_prefixes    = ["inbox/"]
    write_prefixes   = ["results/", "manifests/"]
    secrets          = ["anthropic-api-key", "client-api-keys"]
    object_lock_days = 90
    expire_days      = 90
    llm_alarms       = { event = "invoice_processed", daily_cost_budget_usd = 100 }
    database         = { multi_az = true }
  }
}
