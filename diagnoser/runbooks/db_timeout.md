# Database connections exhausted or timing out
Signs: connection pool full, requests waiting for a connection, query or connect timeouts.
Fix:
1. Check active connections and find long-running queries.
2. Stop the blocking query if it is safe to do so.
3. Check for code that does not return connections to the pool.
4. Raise the pool size only if the database has spare capacity.
