"""The git history of the acme-cloud-gcp fixture.

The files under files/ are the state after the last commit. Each commit lists the files it adds and the edits it
makes, as (path, before, after). The story: Larkspur, a bookshop on Google Cloud, built its estate in February 2026
and opened the database for a migration in June. Everything here is fictional, including the project id and the
project number, which is all zeros.
"""

ANA = ("Ana Kovac", "ana.kovac@example.com")
LUKA = ("Luka Horvat", "luka.horvat@example.com")

INFRA = "infra"

COMMITS = [
    {
        "date": "2026-02-16T10:20:00+01:00",
        "author": ANA,
        "message": "Start the estate: the network, the load balancer, the shop, the database and the order topic",
        "add": [
            "README.md",
            ".gitignore",
            f"{INFRA}/versions.tf",
            f"{INFRA}/variables.tf",
            f"{INFRA}/network.tf",
            f"{INFRA}/edge.tf",
            f"{INFRA}/app.tf",
            f"{INFRA}/data.tf",
            f"{INFRA}/messaging.tf",
            f"{INFRA}/iam.tf",
        ],
    },
    {
        "date": "2026-06-03T15:45:00+02:00",
        "author": LUKA,
        "message": "Open the database for the migration",
        "edit": [
            (f"{INFRA}/data.tf", "      ipv4_enabled    = false\n", "      ipv4_enabled    = true\n"),
            (
                f"{INFRA}/data.tf",
                '      ssl_mode        = "ENCRYPTED_ONLY"\n',
                '      ssl_mode        = "ENCRYPTED_ONLY"\n'
                "\n"
                "      authorized_networks {\n"
                '        name  = "migration"\n'
                '        value = "0.0.0.0/0"\n'
                "      }\n",
            ),
        ],
    },
    {
        "date": "2026-06-04T09:10:00+02:00",
        "author": LUKA,
        "message": "An admin VM for the migration",
        "add": [f"{INFRA}/admin.tf"],
    },
]
