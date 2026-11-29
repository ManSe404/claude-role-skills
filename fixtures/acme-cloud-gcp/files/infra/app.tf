resource "google_artifact_registry_repository" "images" {
  repository_id = "larkspur-images"
  location      = var.region
  format        = "DOCKER"

  cleanup_policies {
    id     = "keep-recent"
    action = "KEEP"

    most_recent_versions {
      keep_count = 20
    }
  }
}

resource "google_cloud_run_v2_service" "web" {
  name                = "${local.prefix}-web"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  deletion_protection = true

  template {
    service_account = google_service_account.web.email

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"

      network_interfaces {
        network    = google_compute_network.main.id
        subnetwork = google_compute_subnetwork.app.id
      }
    }

    containers {
      image = "${local.registry}/shop-web:3.4.2"

      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }

      env {
        name  = "DB_HOST"
        value = google_sql_database_instance.orders.private_ip_address
      }

      env {
        name  = "ORDERS_TOPIC"
        value = google_pubsub_topic.orders.id
      }

      env {
        name = "DB_PASSWORD"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.db_password.secret_id
            version = "latest"
          }
        }
      }
    }
  }
}

resource "google_cloud_run_v2_service" "worker" {
  name                = "${local.prefix}-worker"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  deletion_protection = true

  template {
    service_account = google_service_account.worker.email

    containers {
      image = "${local.registry}/shop-worker:latest"

      env {
        name  = "SMTP_HOST"
        value = "smtp.example.com"
      }

      env {
        name  = "SMTP_PASSWORD"
        value = "fake-smtp-password-not-real-7Qm"
      }

      env {
        name  = "EXPORTS_BUCKET"
        value = google_storage_bucket.exports.name
      }
    }
  }
}
