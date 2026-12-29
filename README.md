# Banking transaction monitoring

A PostgreSQL project for storing banking transactions and identifying suspicious
high-value and rapid-transaction activity.

## Build the database

Create a PostgreSQL database, then run the setup script from the repository root:

```sh
createdb banking_monitoring
psql -v ON_ERROR_STOP=1 -d banking_monitoring -f sql/build.sql
```

The build script creates the tables and inserts sample data. It is safe to run
again: existing sample records are left unchanged.

## Run the monitoring rules

```sh
psql -d banking_monitoring -f sql/monitoring_queries.sql
```

The query reports posted transactions of at least `$10,000` and accounts with
at least three posted transactions in the last 10 minutes. Sample timestamps
are relative to setup time, so the seeded high-value and rapid-activity alerts
are visible immediately after building.

## Project files

- `sql/schema.sql` defines customers, accounts, and transactions.
- `sql/seed.sql` inserts sample customers, accounts, and transactions.
- `sql/monitoring_queries.sql` contains the monitoring rules.
- `sql/build.sql` runs the schema and seed scripts in one transaction.
