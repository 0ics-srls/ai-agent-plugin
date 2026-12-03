-- The UPDATE of the operator Tool record_set_note, with literals: a write Tool is tested here (tool tests are read-only).
-- Separate statements: inside one statement a data-modifying CTE does not see its own change.
INSERT INTO records (id, data, row_hash, source_id) VALUES ('r1', '{"name": "first"}', 'h1', 's1');
UPDATE records SET note = NULLIF('checked', '') WHERE id = 'r1';
SELECT coalesce((SELECT note = 'checked' FROM records WHERE id = 'r1'), false) AS ok
