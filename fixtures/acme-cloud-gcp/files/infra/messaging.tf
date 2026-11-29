resource "google_pubsub_topic" "orders" {
  name = "orders"
}

resource "google_pubsub_subscription" "orders_worker" {
  name                 = "orders-worker"
  topic                = google_pubsub_topic.orders.id
  ack_deadline_seconds = 60

  push_config {
    push_endpoint = "${google_cloud_run_v2_service.worker.uri}/orders"

    oidc_token {
      service_account_email = google_service_account.worker.email
    }
  }
}

resource "google_monitoring_alert_policy" "web_errors" {
  display_name = "Shop web errors"
  combiner     = "OR"

  conditions {
    display_name = "5xx responses"

    condition_threshold {
      filter          = "metric.type = \"run.googleapis.com/request_count\""
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      duration        = "300s"
    }
  }
}
