resource "google_compute_firewall" "admin_ssh" {
  name          = "${local.prefix}-admin-ssh"
  network       = google_compute_network.main.id
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["admin"]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_compute_instance" "admin" {
  name         = "${local.prefix}-admin"
  machine_type = "e2-small"
  zone         = "europe-west1-b"
  tags         = ["admin"]

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.app.id

    access_config {}
  }

  service_account {
    email  = "000000000000-compute@developer.gserviceaccount.com"
    scopes = ["cloud-platform"]
  }

  shielded_instance_config {
    enable_secure_boot = true
  }
}
