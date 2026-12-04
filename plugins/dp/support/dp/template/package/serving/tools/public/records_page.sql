SELECT id, data, updated_at
  FROM records
 WHERE @q IS NULL OR data::text ILIKE '%' || @q || '%'
 ORDER BY id
