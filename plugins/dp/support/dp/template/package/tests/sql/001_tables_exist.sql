-- Runs as the dataset owner in a transaction that is rolled back. The last result: exactly one row, first column true.
SELECT count(*) = 2 AS ok
  FROM information_schema.tables
 WHERE table_schema = current_schema() AND table_name IN ('records', 'record_changes')
