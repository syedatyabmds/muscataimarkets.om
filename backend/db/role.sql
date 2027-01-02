-- The API's own database user. Run before schema.sql, with FORMS_DB_PASSWORD set.
\getenv password FORMS_DB_PASSWORD
CREATE ROLE forms_api LOGIN PASSWORD :'password' CONNECTION LIMIT 10;
GRANT CONNECT ON DATABASE postgresdb TO forms_api;
