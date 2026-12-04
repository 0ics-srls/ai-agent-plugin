SELECT pos, record_id, op, changed_at,
       (SELECT r.data FROM records r WHERE r.id = record_changes.record_id) AS data
  FROM record_changes
 ORDER BY pos
