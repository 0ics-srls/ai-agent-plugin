SELECT id, data, note, updated_at
  FROM records
 ORDER BY updated_at DESC, id
 LIMIT COALESCE(@take, 50) OFFSET COALESCE(@skip, 0)
