const userId = getUserId();
const rows = db.query("SELECT * FROM users WHERE id = ?", [userId]);
const byTemplate = db.query(`SELECT * FROM users WHERE id = $1`, [userId]);

// Messages, not SQL.
const updated = `Failed to update ${userId}`;
const removed = `Could not delete ${userId}`;
const joined = "Failed to update " + userId;
