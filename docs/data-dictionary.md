# Data dictionary

Phase 0 has no application tables, columns, keys or healthcare records. PostgreSQL's system catalogs are not business data.

In Phase 1, document each implemented table's purpose and grain, then each column's type, nullability, units, source, identifiers, relationships and checks. In particular, distinguish a claim from a payment transaction and a rejected input from an accepted payment.
