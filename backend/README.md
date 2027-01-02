# Forms API

Receives the enquiry forms on muscataimarkets.om, checks them and saves them to Postgres.

    Form page -> Caddy -> this API -> Postgres (postgresdb, schema forms)

| Request | Saved in |
|---|---|
| `POST /muscataimarkets/forms/business-enquiry` | `business_enquiry` |
| `POST /muscataimarkets/forms/project-consultation` | `project_consultation` |
| `POST /muscataimarkets/forms/ai-solutions-enquiry` | `ai_solutions_enquiry` |

| Response | Meaning |
|---|---|
| 201 | Saved, or a repeat of an entry already saved |
| 413 | The request is larger than 64 KB |
| 422 | A field is missing or wrong; nothing was saved |
| 429 | More than 10 requests from one visitor in 10 minutes |
| 503 | The database could not save it, or did not answer within 8 seconds |

Entries cannot be read through the API, and its database user can only add them.

## Run on a laptop

In this folder, copy `.env.example` to `.env`, set both passwords, then:

    docker compose up --build -d                                    # http://127.0.0.1:8090
    docker compose --profile test run --rm --build test             # run the tests
    docker compose --profile test down                              # stop, and erase the test data

The tests also compare the rules with the form pages in this repository.

Use dummy data only. The local database is empty at every start.

## Set up on the server

`deploy/compose.yaml` and a private `.env` with `FORMS_DB_PASSWORD` go in one folder.
Create the database user and tables once. It is all or nothing, and stops if they exist:

    cat role.sql schema.sql | docker exec -i --env-file .env postgres-pgvector sh -c \
      'psql -X -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d postgresdb -f -'

Then start the API with `docker compose up -d --wait`.

## Deployment

Merging a change in `backend/` into `main` runs the tests, builds the image and sends it
to `deploy/deploy.sh` on the server. If the new version is not healthy, the script
starts the one before it again. The script keeps both, as `latest` and `previous`, each
also tagged with its version. To see them: `docker image ls muscat-forms-api`.

Every change must update both `version.txt` and `CHANGELOG.md`:

- Patch (`1.0.1`): a fix
- Minor (`1.1.0`): something new that breaks nothing, such as a new form
- Major (`2.0.0`): a change that breaks existing use, such as renaming a field or URL

A version number already used for different code is not deployed.

Changes to `db/` or `deploy/` are not deployed automatically. Apply them by hand, and
back up the database before changing its tables.

## Add a form

1. Add its table and `GRANT INSERT` to `db/schema.sql`.
2. Add its model and route to `app/forms.py`.
3. Add a sample entry to `tests/samples.py`; the shared tests then cover it.

## Good to know

- Run one process only: the rate limit is counted in memory and restarts with the app.
- Repeats are recognised within fixed ten-minute windows, so two identical entries
  sent just before and after a window ends are both saved.
