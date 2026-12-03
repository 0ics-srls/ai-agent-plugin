WITH upd AS (
  UPDATE records
     SET note = NULLIF(@note, '')
   WHERE id = @id
  RETURNING id, note)
SELECT (SELECT id FROM upd) AS id,
       (SELECT note FROM upd) AS note,
       (SELECT count(*) FROM upd) AS affected_rows
