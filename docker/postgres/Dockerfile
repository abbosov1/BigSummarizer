FROM pgvector/pgvector:pg16
COPY init.sql /docker-entrypoint-initdb.d/01-init.sql
RUN chmod 644 /docker-entrypoint-initdb.d/01-init.sql
