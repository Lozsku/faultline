# Every AI answer, to be checked by a person

Made by `experiments/sheet.py`. **Counted as** is the verdict used in the paper: first by label, then after an AI assistant (Claude) read the explanation. Changed verdicts are marked. The reasons are in each `hand.json`.

## cp7-proof

### slow-database

**What really happened:** The index behind the order history was dropped.

- **1-slow-database/ai-a**, counted as **right**
  - database: missing index, 100% sure. The query `SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20` scans the orders table because there is no index on customer_id. As the orders table grew to over a million rows, this query became slower, causing /customers/{customer_id}/orders to take longer.
  - Suggested fix: Create an index on the customer_id column in the orders table: CREATE INDEX idx_orders_customer_id ON orders (customer_id);
- **1-slow-database/ai-b**, counted as **right**
  - database: missing index, 95% sure. The orders table has grown to over 1 million rows, but lacks an index on customer_id, causing the query `SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20` used by `/customers/{customer_id}/orders` to perform a sequential scan which takes longer as the table grows.
  - Suggested fix: Add an index on the orders table for the customer_id column (e.g., CREATE INDEX idx_orders_customer_id ON orders(customer_id)).
- **2-slow-database/ai-a**, counted as **right**
  - database: missing index, 90% sure. The orders table has over a million rows but lacks an index on customer_id, causing the query SELECT * FROM orders WHERE customer_id = %s ORDER BY DESC to do a sequential scan and slow down /customers/{customer_id}/orders.
  - Suggested fix: Create an index on orders(customer_id) to speed up customer order lookups.
- **2-slow-database/ai-b**, counted as **right**
  - database: missing index, 90% sure. The orders table lacks an index on customer_id, causing the SELECT query filtering by customer_id to perform a sequential scan on over a million rows as data volume grew, which makes fetching customer orders slow.
  - Suggested fix: Create an index on the orders table for the customer_id column (CREATE INDEX idx_orders_customer_id ON orders(customer_id);).
- **3-slow-database/ai-a**, counted as **right**
  - database: missing index, 90% sure. The orders table has grown to over a million rows with only a primary key index on id, making the query SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20 used by /customers/{customer_id}/orders perform a sequential scan. As the table grows, this query becomes increasingly slow, causing the endpoint latency to rise.
  - Suggested fix: Add an index on the orders table for customer_id (and optionally created_at) to speed up customer order lookups.
- **3-slow-database/ai-b**, counted as **right**
  - database: missing index, 90% sure. The query `SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20` became slow because the table `orders` has over a million rows and lacks an index on `customer_id`, causing a sequential scan for customer order lookups.
  - Suggested fix: Add an index on the orders table for customer_id: CREATE INDEX idx_orders_customer_id ON orders (customer_id);

### bad-deploy

**What really happened:** orders 1.1.0 crashes when someone buys 3 of the same product.

- **1-bad-deploy/ai-a**, counted as **right**
  - orders: code change, 100% sure. The orders service was updated to version 1.1.0, introducing a bulk discount calculation that looks up `BULK_DISCOUNT[line.quantity]`. When customers order 3 or more items of the same product, a KeyError occurs because quantity 3 is not defined in the `BULK_DISCOUNT` dictionary, causing the `/orders` endpoint to fail.
  - Suggested fix: Update the `BULK_DISCOUNT` dictionary in `shop/orders.py` to include quantities of 3 and above, or handle missing keys gracefully with `.get(line.quantity, 0)`.
- **1-bad-deploy/ai-b**, counted as **right**
  - orders: code change, 100% sure. A recent deployment of orders version 1.1.0 introduced a bulk discount calculation that assumes BULK_DISCOUNT contains an entry for every possible quantity (e.g. quantities greater than 2). When customers order more than 2 items of the same product, BULK_DISCOUNT[line.quantity] raises a KeyError, causing orders to fail.
  - Suggested fix: Roll back orders to version 1.0.0 or update BULK_DISCOUNT to handle quantities greater than 2 (e.g., using a .get() with a default value).
- **2-bad-deploy/ai-a**, counted as **right**
  - orders: code change, 100% sure. Orders version 1.1.0 introduced a bulk discount calculation that looks up quantities in BULK_DISCOUNT dictionary. When a customer orders a quantity not present in the dictionary (such as quantity 3), it raises a KeyError, causing the /orders request to fail.
  - Suggested fix: Update BULK_DISCOUNT to include all expected quantities or handle missing keys gracefully in orders.py.
- **2-bad-deploy/ai-b**, counted as **right**
  - orders: code change, 100% sure. The orders service was updated to version 1.1.0 with a new bulk discount dictionary that only defines discounts for quantities 1 and 2. When customers order a quantity greater than 2, the lookup in BULK_DISCOUNT raises a KeyError, causing the request to fail.
  - Suggested fix: Update the BULK_DISCOUNT dictionary in orders.py to include all expected quantities or handle missing keys with a default value (e.g., BULK_DISCOUNT.get(line.quantity, 0)).
- **3-bad-deploy/ai-a**, counted as **right**
  - orders: code change, 100% sure. The newly deployed orders service version 1.1.0 introduced a bulk discount calculation using BULK_DISCOUNT, which only defines keys for 1 and 2 items. When customers buy 3 or more of the same item, line.quantity is 3, causing a KeyError and failing the /orders request.
  - Suggested fix: Add entries for larger quantities to the BULK_DISCOUNT dictionary or handle missing keys gracefully in shop/orders.py.
- **3-bad-deploy/ai-b**, counted as **right**
  - orders: code change, 100% sure. The orders service was updated to version 1.1.0 with a new bulk discount feature (BULK_DISCOUNT) that only defines keys for quantities 1 and 2. When customers order a quantity of 3 or more items of the same product, accessing BULK_DISCOUNT[line.quantity] raises a KeyError, causing /orders requests to fail with a 500 error.
  - Suggested fix: Add missing entries to BULK_DISCOUNT in orders.py (e.g., 3: 10, etc.) or handle missing quantities safely with .get().

### payment-outage

**What really happened:** The payments service was stopped.

- **1-payment-outage/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing requests to /orders to fail when they attempt to connect to payments.
  - Suggested fix: Restart the payments service.
- **1-payment-outage/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited and is no longer running, causing the orders service to fail when it attempts to make POST requests to /payments.
  - Suggested fix: Restart the payments service.
- **2-payment-outage/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited, causing requests to /orders to fail when trying to reach the payments service.
  - Suggested fix: Restart the payments service.
- **2-payment-outage/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing the orders service to fail when trying to reach it for processing order payments.
  - Suggested fix: Restart the payments service.
- **3-payment-outage/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service was recently deployed with a code change and has now crashed/exited, causing requests to /orders to fail when trying to call the payments service.
  - Suggested fix: Restart or fix the payments service to restore its operation.
- **3-payment-outage/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing orders to fail when trying to connect to it during checkout requests (/orders).
  - Suggested fix: Restart the payments service and investigate why it exited.

### slow-release

**What really happened:** orders 1.1.0 compares customer numbers as text, so the index is of no use.

- **1-slow-release/ai-a**, counted as **right**
  - orders: code change, 100% sure. A recent code change in the orders service updated the query for /customers/{customer_id}/orders to cast customer_id to text (customer_id::text = %s::text). This prevents Postgres from using the btree (customer_id, created_at DESC) index, resulting in a sequential scan that causes the endpoint to be slow.
  - Suggested fix: Revert the query change in orders.py so that customer_id is compared directly without casting to text, allowing Postgres to use the btree index again.
- **1-slow-release/ai-b**, counted as **right**
  - orders: code change, 100% sure. A code change in orders 1.1.0 changed the SQL query for /customers/{customer_id}/orders to use `customer_id::text = %s::text`, which prevents Postgres from using the btree (customer_id, created_at DESC) index and causes a sequential scan/slower query performance.
  - Suggested fix: Revert the query in orders.py to use `customer_id = %s` so the database can use the existing index again.
- **2-slow-release/ai-a**, counted as **right**
  - orders: code change, 100% sure. A recent code change in the orders service changed the database query for customer orders to cast customer_id to text (customer_id::text = %s::text), which prevents Postgres from using the existing btree index on (customer_id, created_at DESC) and causes a sequential scan that slows down the request.
  - Suggested fix: Revert the query change in orders.py back to using `customer_id = %s` so that the database index can be utilized again.
- **2-slow-release/ai-b**, counted as **right**
  - orders: code change, 100% sure. A code change in orders v1.1.0 modified the database query for customer orders to cast customer_id to text (customer_id::text = %s::text), which prevents Postgres from using the btree (customer_id, created_at DESC) index efficiently and causes full table scans or slower index matching. This makes the endpoint /customers/{customer_id}/orders slow.
  - Suggested fix: Revert the database query change in orders.py so that it compares customer_id directly without the ::text cast, allowing Postgres to use the btree (customer_id, created_at DESC) index again.
- **3-slow-release/ai-a**, counted as **right**
  - orders: code change, 100% sure. A code change in the orders service modified the database query for customer orders to cast customer_id to text, which prevents Postgres from using the btree index on (customer_id, created_at DESC) and causes a slow sequential scan.
  - Suggested fix: Revert the query in orders.py back to using customer_id without the explicit text cast so that the index can be used again.
- **3-slow-release/ai-b**, counted as **right**
  - orders: code change, 100% sure. A code change in the orders service modified the database query for /customers/{customer_id}/orders to use customer_id::text = %s::text instead of customer_id = %s. Because the orders table has an index on customer_id, casting the column to text prevents Postgres from using the index, causing a sequential scan over a million rows and making the endpoint slow.
  - Suggested fix: Revert the query in orders.py to compare customer_id directly without casting to text, allowing Postgres to use the btree index.

### blocked-table

**What really happened:** Something holds a lock on the payments table, so queries wait.

- **1-blocked-table/ai-a**, counted as **wrong**
  - payments: too many connections, 90% sure. Database connection pool exhaustion in the payments service (due to connection leaks, contention, or too many active queries/locks) causes requests to time out, which leads to 43% failure rate on /orders when it calls payments.
  - Suggested fix: Investigate database connection pool limits and release leaking connections in the payments service.
- **1-blocked-table/ai-b**, counted as **right**
  - database: lock or blocked query, 90% sure. Database queries are timing out due to lock contention or connection pool saturation, causing payments to timeout trying to get a DB connection, which in turn causes orders to fail when calling payments.
  - Suggested fix: Identify and terminate the blocked queries or locks in the database, and verify the connection pool settings in the payments service.
- **2-blocked-table/ai-a**, counted as **right**
  - database: lock or blocked query, 100% sure. The database has queries waiting for locks, which exhausts the connection pool in the payments service. This causes payments requests to time out, leading to failures in the orders service.
  - Suggested fix: Identify and kill the blocking database transaction or query holding the lock on the database tables.
- **2-blocked-table/ai-b**, counted as **right** (changed after reading)
  - payments: lock or blocked query, 100% sure. The payments service is timing out trying to acquire a database connection from the connection pool because the database is experiencing lock waits and statement timeouts, causing payment requests to fail and leading to order failures.
  - Suggested fix: Identify and resolve the database lock contention and check the database connection pool configuration for the payments service.
- **3-blocked-table/ai-a**, counted as **wrong**
  - payments: too many connections, 90% sure. The payments service is running out of database connections from its connection pool, leading to PoolTimeout errors when handling requests from orders. This causes payments to time out or fail, which in turn leads to orders failing during checkout.
  - Suggested fix: Increase the connection pool size or inspect why database connections are held or exhausted in the payments service.
- **3-blocked-table/ai-b**, counted as **wrong**
  - payments: too many connections, 90% sure. The database connection pool is exhausted or connections are locked up, causing the payments service to time out when acquiring connections. This leads to payment requests failing or timing out, which in turn causes orders requests to fail when calling payments.
  - payments: code change, 60% sure. A recent code deployment modified logging in the payments service, but it appears to be a trivial log message change rather than a functional breaking change, making it an unlikely primary cause.
  - Suggested fix: Check for database connection leaks or locks in the payments service, and increase the connection pool size or inspect lingering transactions.

### slow-bank

**What really happened:** The outside bank became 10 times slower.

- **1-slow-bank/ai-a**, counted as **right**
  - bank: slow dependency, 100% sure. The payments service became slow when communicating with the outside bank, taking around 500-1750 ms instead of 62 ms, which caused the orders service calls to /payments to take much longer and made /orders slow for customers.
  - Suggested fix: Investigate the outside bank's API performance or network connectivity to the bank.
- **1-slow-bank/ai-b**, counted as **right**
  - payments: slow dependency, 90% sure. The payments service /payments became slow during the incident, which caused the orders service to wait longer when calling /orders, making /orders slow as well.
  - payments: code change, 20% sure. A minor log message change was recently deployed to payments, though it is likely unrelated to the performance slowdown.
  - Suggested fix: Investigate why the payments service /payments is taking longer to respond (e.g., checking external bank latency or resource constraints in the payments service).
- **2-slow-bank/ai-a**, counted as **wrong**
  - nowhere: nothing is wrong, 10% sure. The code change in payments service only changed a log message string and did not impact performance or cause the slow down.
  - Suggested fix: No action is needed as the system is healthy and the recent change is purely cosmetic.
- **2-slow-bank/ai-b**, counted as **right**
  - payments: slow dependency, 100% sure. The /orders endpoint calls the payments service, which has become slow (increasing from ~49ms to ~542ms), causing orders to take significantly longer overall.
  - Suggested fix: Investigate why the payments service /payments endpoint is responding slowly.
- **3-slow-bank/ai-a**, counted as **right**
  - payments: slow dependency, 90% sure. The payments service (which handles payment processing for /orders) slowed down significantly, taking over 400ms longer per request. Because /orders relies on /payments to complete purchases, the delay in payments directly causes /orders to become slow.
  - Suggested fix: Investigate why the payments service or its call to the bank became slow.
- **3-slow-bank/ai-b**, counted as **right**
  - payments: slow dependency, 10% sure. The payments service call from orders has become slower during the incident, which causes the /orders endpoint to take longer. However, there are no errors and database connections are healthy.
  - nowhere: nothing is wrong, 5% sure. A recent deployment changed a log string in payments.py, but this is merely a log message formatting change and does not affect performance.
  - Suggested fix: Investigate the external bank or payments service performance to see why calls are taking longer.

### restarting

**What really happened:** payments keeps going down for 4 s and coming back for 5 s.

- **1-restarting/ai-a**, counted as **right**
  - payments: service down, 95% sure. The payments service has been crashing and restarting repeatedly, causing connection errors when the orders service attempts to reach it during checkout (/orders).
  - Suggested fix: Check the logs of the payments service for crash loops or exceptions, and fix the underlying application error causing it to restart.
- **1-restarting/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service is crashing/exiting repeatedly, which causes the orders service to fail when trying to process payments for /orders requests.
  - Suggested fix: Check why the payments service is exiting/crashing (e.g. unhandled exception or SIGTERM) and restart it.
- **2-restarting/ai-a**, counted as **right**
  - payments: service down, 90% sure. The payments service is repeatedly crashing and restarting (as seen in its shutdown and startup logs), which causes orders to occasionally fail with ConnectError when it tries to make a payment request while payments is down.
  - Suggested fix: Investigate why the payments service is crashing and fix the underlying exception or resource issue causing the restarts.
- **2-restarting/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service is repeatedly restarting and crashing during the incident, causing name resolution or connection errors when the orders service attempts to reach it.
  - Suggested fix: Investigate and fix the crash or restart loop in the payments service.
- **3-restarting/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service is restarting repeatedly (or recently started), causing connection errors and timeouts when the orders service tries to call it during checkout (/orders).
  - payments: code change, 30% sure. A recent deployment to the payments service might have introduced instability causing it to restart, though the change itself was only a log message update.
  - Suggested fix: Check the payments service logs or deployment configuration to see why it is restarting and ensure it remains stable.
- **3-restarting/ai-b**, counted as **right**
  - payments: service down, 90% sure. The payments service recently restarted (uptime 4 seconds) and connection errors occurred when the orders service tried to reach it, causing some /orders requests to fail.
  - Suggested fix: Ensure proper service discovery, high availability, or retry logic between the orders and payments services so temporary restarts do not cause order failures.

### bad-prices

**What really happened:** A price import multiplied all prices by 100,000. Totals no longer fit in the column.

- **1-bad-prices/ai-a**, counted as **wrong** (changed after reading)
  - database: bad data, 100% sure. Order totals in cents are becoming too large to fit into a standard integer database column, causing a 'NumericValueOutOfRange: integer out of range' database error when inserting new orders.
  - Suggested fix: Migrate the order total column type in the database from integer to bigint to accommodate larger values.
- **1-bad-prices/ai-b**, counted as **wrong** (changed after reading)
  - orders: bad data, 100% sure. Orders total_cents exceeded the integer range limits for the database column during order creation, resulting in NumericValueOutOfRange errors and causing 41% of requests to /orders to fail.
  - Suggested fix: Increase the database column size for total_cents or fix the order calculation logic to prevent integer overflow.
- **2-bad-prices/ai-a**, counted as **wrong**
  - orders: code change, 100% sure. When creating an order, the total_cents value calculated can exceed the maximum integer range supported by the database integer type, causing a NumericValueOutOfRange error which fails the /orders requests.
  - Suggested fix: Update the database column type for monetary fields to bigint or adjust order totals to fit within integer range.
- **2-bad-prices/ai-b**, counted as **wrong** (changed after reading)
  - database: bad data, 100% sure. Order total amounts (in cents) exceed the maximum value of a 32-bit integer column in the database, causing a NumericValueOutOfRange integer out of range error during INSERT INTO orders.
  - Suggested fix: Alter the total_cents column in the orders table to a 64-bit integer (BIGINT) and handle existing large values.
- **3-bad-prices/ai-a**, counted as **wrong** (changed after reading)
  - database: bad data, 100% sure. When creating an order with a very large total amount in cents, the generated integer exceeds the PostgreSQL integer range (or column type limit), causing a NumericValueOutOfRange error which fails the /orders requests.
  - Suggested fix: Change the database column type for monetary amounts (such as total_cents) from standard integer to bigint to support larger values without overflowing.
- **3-bad-prices/ai-b**, counted as **wrong** (changed after reading)
  - database: bad data, 100% sure. As order IDs reached the limit of the integer type (e.g. 1012622), inserting new orders caused a NumericValueOutOfRange error in PostgreSQL, leading to /orders failures.
  - Suggested fix: Alter the orders table id column (and related foreign keys) to a bigint to support larger values.

### two-at-once

**What really happened:** The index was dropped and payments was stopped. Both must be found.

- **1-two-at-once/ai-a**, counted as **wrong**
  - payments: service down, 100% sure. The payments service has crashed/exited, causing requests to /orders to fail with connection errors when trying to reach it. This also explains why database queries for fetching customer orders are slightly slower due to load/connection patterns or db cache state, though the main customer-facing failure is the payments service being down.
  - Suggested fix: Restart the payments service.
- **1-two-at-once/ai-b**, counted as **wrong**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing orders to fail when they attempt to communicate with it during checkout (/orders).
  - Suggested fix: Restart the payments service.
- **2-two-at-once/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service has shut down / exited, causing requests to /orders to fail when trying to reach it.
  - database: missing index, 95% sure. As the orders table has grown to over a million rows, queries fetching orders by customer_id without an index are becoming slower.
  - Suggested fix: Restart the payments service and add an index on the orders table for customer_id.
- **2-two-at-once/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service process exited and shut down, causing requests to /orders to fail with connection errors when trying to reach it.
  - database: missing index, 90% sure. The database table for orders grew large (over one million rows), causing the query fetching customer orders to slow down because it lacks an index on customer_id.
  - Suggested fix: Restart the payments service and add an index on customer_id to the orders table in the database.
- **3-two-at-once/ai-a**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited (shut down), causing the orders service to fail when trying to reach it for processing orders.
  - database: missing index, 90% sure. The database query to fetch customer orders is slow because the orders table has grown to over a million rows and lacks an index on customer_id.
  - Suggested fix: Restart the payments service and add an index on customer_id to the orders table.
- **3-two-at-once/ai-b**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing requests to /orders to fail with connection errors when they try to contact the payments service.
  - database: missing index, 90% sure. The orders table has grown to over 1 million rows without an index on customer_id, making queries for customer orders increasingly slow.
  - Suggested fix: Restart the payments service and add an index on customer_id to the orders table.

### healthy

**What really happened:** Nothing was wrong.

- **1-healthy/ai-a**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. The recent deployment only changed a log message format string, and all services, databases, and page metrics show normal healthy operation with zero errors and typical latencies.
  - Suggested fix: No fix is needed as the shop is fully operational and healthy.
- **1-healthy/ai-b**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. The shop is entirely healthy and functioning normally. A colleague merely asked what was wrong, and no incident occurred.
  - Suggested fix: Tell the colleague that everything is operating normally and no alarms or errors have occurred.
- **2-healthy/ai-a**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. All services, pages, and database queries are running normally with zero failures, healthy response times, and no errors in the logs or database. The shop is completely healthy and nothing is broken.
  - Suggested fix: Tell your colleague that the shop is healthy and functioning normally.
- **2-healthy/ai-b**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. No errors or performance issues were found across any services or the database, and all pages and endpoints are healthy and functioning normally. The shop is completely healthy and nothing is broken.
  - Suggested fix: Tell the colleague that the shop is running fine and no alarms have been triggered.
- **3-healthy/ai-a**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. Nothing is actually broken in the shop; the recent change was merely a harmless refactoring of a log message in the payments service. The shop is healthy, and the colleague's concern was a false alarm.
  - Suggested fix: Reassure the colleague that the shop is running normally and no action is needed.
- **3-healthy/ai-b**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. There is no incident; the services are healthy, error rates are 0%, and the drop in request volume is simply due to the fact that request data arrives about 12 seconds late (as noted in step_times) while the incident was noticed 0 seconds ago.
  - Suggested fix: No action needed, the shop is operating normally.

## cp7-together

### slow-database

**What really happened:** The index behind the order history was dropped.

- **1-slow-database/ai**, counted as **right**
  - database: missing index, 90% sure. The query `SELECT * FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20` became slower due to the growing volume of rows in the orders table without a proper index on `customer_id`, increasing database query time and slowing down `/customers/{customer_id}/orders`.
  - Suggested fix: Add an index on the orders table for the customer_id column (e.g., CREATE INDEX idx_orders_customer_id ON orders(customer_id);).

### bad-deploy

**What really happened:** orders 1.1.0 crashes when someone buys 3 of the same product.

- **1-bad-deploy/ai**, counted as **right**
  - orders: code change, 100% sure. A recent code change in the orders service introduced a bulk discount calculation that attempts to look up line.quantity in BULK_DISCOUNT, raising a KeyError when customers order quantities other than 1 or 2 (such as 3). This causes requests to /orders to fail with an uncaught exception.
  - Suggested fix: Fix the bulk discount lookup in orders.py so it gracefully handles quantities not present in the BULK_DISCOUNT dictionary (e.g. using .get()), or revert the deployment.

### payment-outage

**What really happened:** The payments service was stopped.

- **1-payment-outage/ai**, counted as **right**
  - payments: service down, 100% sure. The payments service crashed and exited, causing requests from the orders service to fail with connection errors when trying to reach it.
  - Suggested fix: Restart the payments service and investigate why it crashed upon startup or shortly after deployment.

### slow-release

**What really happened:** orders 1.1.0 compares customer numbers as text, so the index is of no use.

- **1-slow-release/ai**, counted as **right**
  - orders: code change, 100% sure. A recent code change in orders service (v1.1.0) replaced the query for customer orders with one using `customer_id::text = %s::text`, which prevents Postgres from using the btree index on `(customer_id, created_at DESC)`. This caused a sequential table scan on the large orders table, making the endpoint slow.
  - Suggested fix: Revert the orders query to filter by `customer_id = %s` directly so that the existing index can be used again.

### blocked-table

**What really happened:** Something holds a lock on the payments table, so queries wait.

- **1-blocked-table/ai**, counted as **right**
  - database: lock or blocked query, 95% sure. The database is experiencing statement timeouts and lock contention, preventing the payments service from acquiring database connections from the pool. As a result, requests to /payments time out, causing the orders service to fail when trying to process new orders.
  - Suggested fix: Investigate and resolve the database locks and blocked queries to allow the payments service to acquire connections and process requests.

### slow-bank

**What really happened:** The outside bank became 10 times slower.

- **1-slow-bank/ai**, counted as **wrong**
  - nowhere: nothing is wrong, 10% sure. The payments service was recently deployed with a log message change, but there are no errors and database performance is normal. The recent change does not affect performance, and no actual issue is present.
  - Suggested fix: No fix is required as the system is operating normally.

### restarting

**What really happened:** payments keeps going down for 4 s and coming back for 5 s.

- **1-restarting/ai**, counted as **right**
  - payments: service down, 100% sure. The payments service is repeatedly crashing and restarting (or running unstable/crashing intermittently), which causes connection errors when the orders service tries to reach it during checkout (/orders).
  - Suggested fix: Investigate why the payments service is crashing and fix the application error or resource issue causing it.

### bad-prices

**What really happened:** A price import multiplied all prices by 100,000. Totals no longer fit in the column.

- **1-bad-prices/ai**, counted as **wrong** (changed after reading)
  - database: bad data, 100% sure. Total order amount in cents exceeded the maximum integer value for the database column/type during order creation, resulting in psycopg.errors.NumericValueOutOfRange and causing 44% of /orders requests to fail.
  - Suggested fix: Increase the integer range/size for total_cents/amount_cents in the database schema or prevent orders with excessively large values.

### two-at-once

**What really happened:** The index was dropped and payments was stopped. Both must be found.

- **1-two-at-once/ai**, counted as **right**
  - payments: service down, 100% sure. The payments service has exited/crashed, causing requests to /orders to fail with name resolution or connection errors when attempting to contact it.
  - database: missing index, 90% sure. The orders table grew large (over a million rows) without an index on customer_id, causing queries for /customers/{customer_id}/orders to perform a sequential scan that became slow.
  - Suggested fix: Restart or fix the payments service, and add an index on the customer_id column in the orders table to speed up customer order history queries.

### healthy

**What really happened:** Nothing was wrong.

- **1-healthy/ai**, counted as **right**
  - nowhere: nothing is wrong, 100% sure. Nothing is actually broken in the shop; the recent deployment was purely a cosmetic log message change in the payments service, and the drop in purchase traffic is simply normal quietness or lack of new orders during this period without any underlying failure or error.
  - Suggested fix: No action is needed as the shop and its services are fully healthy.

### wrong-address

**What really happened:** orders was restarted with a typing error in the address of payments. payments itself is fine.

- **1-wrong-address/ai**, counted as **right**
  - orders: configuration, 100% sure. The orders service is trying to connect to the payments service using a hostname or service name that cannot be resolved (Name or service not known), causing POST /payments calls to fail and returning 500 errors to customers.
  - payments: code change, 90% sure. A recent deployment to the payments service occurred just before the incident, which may have introduced a networking or DNS registration issue causing it to be unreachable by the orders service.
  - Suggested fix: Check the DNS configuration or service discovery setup between the orders and payments services, and verify that the payments service is reachable at the expected hostname/port.
- **2-wrong-address/ai**, counted as **wrong**
  - payments: service down, 100% sure. The orders service is unable to resolve the hostname/address of the payments service when attempting to make a request, leading to connection errors and failing /orders requests.
  - Suggested fix: Check the payments service deployment, network configuration, or service discovery to ensure the orders service can reach it.
- **3-wrong-address/ai**, counted as **wrong**
  - payments: service down, 90% sure. The orders service fails to reach the payments service because of a DNS or hostname resolution issue ('Name or service not known'), causing 100% failure rate on /orders requests that attempt to process payments.
  - Suggested fix: Ensure the payments service is running and properly reachable via its hostname/network configuration from the orders service.

### read-only-db

**What really happened:** The database was switched to read-only.

- **1-read-only-db/ai**, counted as **right**
  - database: configuration, 100% sure. The orders service is attempting to execute an INSERT statement within a read-only database transaction during requests to /orders, raising a ReadOnlySqlTransaction error.
  - Suggested fix: Ensure the database transaction for order creation is configured to allow write operations (read_only=False).
- **2-read-only-db/ai**, counted as **right**
  - database: configuration, 100% sure. The orders service is attempting to perform INSERT operations inside a read-only database transaction, causing psycopg.errors.ReadOnlySqlTransaction errors when customers try to place orders at /orders.
  - Suggested fix: Ensure that the database connection used by the orders service is configured for read-write transactions instead of read-only.
- **3-read-only-db/ai**, counted as **right**
  - database: configuration, 90% sure. The orders service is attempting to perform write operations (INSERTs) while connected to the database in a read-only transaction mode, resulting in ReadOnlySqlTransaction errors and causing order creation requests to fail.
  - Suggested fix: Ensure that the database connection configuration or pool used by the orders service does not enforce read-only transactions for write operations.

### slow-payments

**What really happened:** payments 1.1.0 waits half a second on every purchase.

- **1-slow-payments/ai**, counted as **right**
  - payments: code change, 100% sure. A recent code change in the payments service introduced an artificial 0.5-second sleep delay before processing payments, causing the /orders endpoint to take longer to respond.
  - Suggested fix: Remove or reduce the asyncio.sleep(0.5) delay in the payments service.
- **2-slow-payments/ai**, counted as **right**
  - payments: code change, 100% sure. A deployment to the payments service added an artificial 0.5-second delay (asyncio.sleep) in the pay function, causing requests to /orders (which call payments) to take about 500 ms longer.
  - Suggested fix: Revert the change in payments.py that added the 0.5-second sleep, or remove BANK_SECONDS/asyncio.sleep delay if it was added by mistake.
- **3-slow-payments/ai**, counted as **right**
  - payments: code change, 100% sure. A code change was deployed to the payments service adding an artificial sleep of 0.5 seconds per request (await asyncio.sleep(0.5)), which directly caused requests to the /orders endpoint (calling payments) to slow down significantly.
  - Suggested fix: Revert the code change in payments.py that introduced the 0.5 second asyncio.sleep.

### database-down

**What really happened:** The database was stopped.

- **1-database-down/ai**, counted as **right**
  - database: service down, 100% sure. The database service 'db' crashed and exited, causing connection pool timeouts and request failures across all endpoints in the orders service.
  - Suggested fix: Restart the database service 'db' and check its logs to determine why it shut down.
- **2-database-down/ai**, counted as **right**
  - database: service down, 100% sure. The database container ('db') exited, causing the orders service to encounter database connection pool timeouts and hostname resolution failures ('db' name or service not known). This leads to failures across endpoints like /products, /orders, and /customers/{customer_id}/orders.
  - Suggested fix: Restart the database service and investigate why it exited.
- **3-database-down/ai**, counted as **right**
  - database: service down, 100% sure. The Postgres database service stopped, causing database connection errors, pool timeouts, and admin shutdown errors across both orders and payments services, which leads to failures on all endpoints.
  - Suggested fix: Restart the Postgres database service and check why it exited.

### wrong-suspect

**What really happened:** The same price import, seconds after a harmless release of orders.

- **1-wrong-suspect/ai**, counted as **wrong**
  - orders: code change, 100% sure. A numeric value out of range error occurs in the orders service when executing database operations, causing requests to /orders to fail.
  - Suggested fix: Revert the recent orders deployment or fix the data type / integer overflow issue causing the NumericValueOutOfRange error.
- **2-wrong-suspect/ai**, counted as **wrong**
  - orders: code change, 100% sure. The orders service version 1.1.0 was deployed right before the incident, and its code changes (or related code in 1.1.0) caused an integer out of range error during order insertion (INSERT INTO orders), leading to 50% failing requests on /orders.
  - Suggested fix: Roll back the orders service to version 1.0.0 or fix the integer overflow/range bug in the orders 1.1.0 deployment.
- **3-wrong-suspect/ai**, counted as **wrong**
  - orders: code change, 100% sure. A recent deployment of orders 1.1.0 changed log messages or order handling in a way that resulted in an integer out of range error (numeric value out of range) during order insertion, causing 40% of /orders requests to fail.
  - Suggested fix: Revert orders to version 1.0.0 or fix the integer overflow / type issue when calculating or logging order totals.

## cp9-innocent

### bad-deploy

**What really happened:** orders 1.1.0 crashes when someone buys 3 of the same product.

- **1-bad-deploy/ai-after**, counted as **right**
  - orders: code change, 100% sure. The orders service was updated to version 1.1.0 with a new bulk discount feature that references BULK_DISCOUNT using line.quantity as a key. When customers place an order with a quantity not defined in the BULK_DISCOUNT dictionary (such as buying 3 items), it raises a KeyError, causing orders to fail.
  - Suggested fix: Add the missing quantities to the BULK_DISCOUNT dictionary or provide a default fallback value when looking up quantities.
- **1-bad-deploy/ai-before**, counted as **right**
  - orders: code change, 100% sure. A recent code change in orders (version 1.1.0) introduced a BULK_DISCOUNT dictionary that only defines keys 1 and 2. When customers buy 3 or more of the same item, line.quantity is 3 or more, causing a KeyError because the quantity is missing from BULK_DISCOUNT, which results in failing /orders requests.
  - Suggested fix: Update the BULK_DISCOUNT dictionary in orders.py to include quantities greater than 2, or handle missing keys gracefully (e.g. using .get()).

### slow-release

**What really happened:** orders 1.1.0 compares customer numbers as text, so the index is of no use.

- **1-slow-release/ai-after**, counted as **right**
  - orders: code change, 100% sure. A code change in orders 1.1.0 changed the SQL query for /customers/{customer_id}/orders to use `customer_id::text = %s::text`, which prevents Postgres from using the btree (customer_id, created_at DESC) index, causing sequential scans or slow type casting on large tables and making the endpoint slow.
  - Suggested fix: Revert the query in orders.py back to `customer_id = %s` so Postgres can use the index on customer_id and created_at.
- **1-slow-release/ai-before**, counted as **right**
  - orders: code change, 100% sure. A recent code change in the orders service modified the database query for /customers/{customer_id}/orders to use customer_id::text = %s::text instead of customer_id = %s. This prevents Postgres from using the existing btree (customer_id, created_at DESC) index, resulting in a sequential scan or slow type-casting evaluation that causes the endpoint to be slow.
  - Suggested fix: Revert the query in orders.py back to using customer_id = %s so that Postgres can utilize the btree (customer_id, created_at DESC) index.

### slow-payments

**What really happened:** payments 1.1.0 waits half a second on every purchase.

- **1-slow-payments/ai-after**, counted as **right**
  - payments: code change, 100% sure. A recent code change in the payments service introduced an explicit asyncio.sleep(0.5) delay for fraud checks, which directly adds ~500ms to every payment request. Since the orders service calls the payments service during checkout (/orders), this delay causes the /orders endpoint to become slow.
  - Suggested fix: Revert the code change in payments.py that added the asyncio.sleep(0.5) delay.
- **1-slow-payments/ai-before**, counted as **right**
  - payments: code change, 100% sure. A code deployment to the payments service added an explicit asyncio.sleep(0.5) delay per request, causing payments and thus /orders requests to take about 500ms longer.
  - Suggested fix: Revert the payments service deployment or remove the asyncio.sleep(0.5) delay from shop/payments.py.

### wrong-suspect

**What really happened:** The same price import, seconds after a harmless release of orders.

- **1-wrong-suspect/ai-after**, counted as **wrong**
  - orders: code change, 90% sure. The orders service release 1.1.0 changed log formatting or database interactions causing numeric values out of range exceptions during database execution, leading to failures in /orders requests.
  - Suggested fix: Revert the orders service to version 1.0.0 or fix the code in orders.py that triggers the NumericValueOutOfRange exception.
- **1-wrong-suspect/ai-before**, counted as **wrong** (changed after reading)
  - orders: bad data, 100% sure. Orders are placed with total amounts in cents that exceed the integer range of the database column (integer out of range), causing database insertions to fail during order processing.
  - Suggested fix: Change the database column type for order totals/amounts from integer to bigint to support larger cent values.
- **2-wrong-suspect/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. The recent deployment of orders 1.1.0 changed log formatting string variables, but due to a subtle bug or variable ordering in the log call or string interpolation, it evaluates totals in cents as massive numbers or the log line itself causes integer out of range errors when inserting or logging. Specifically, log statements like `order 1017502 is paid, 976800000 cents` show extremely large cent values being calculated or logged, causing integer out of range errors in psycopg/database operations.
  - Suggested fix: Rollback the orders service to version 1.0.0 or fix the log formatting and calculation in orders.py.
- **2-wrong-suspect/ai-before**, counted as **wrong**
  - orders: code change, 90% sure. A recent deployment of the orders service changed VERSION from 1.0.0 to 1.1.0, but more importantly, during order creation, database inserts fail with NumericValueOutOfRange (integer out of range) errors when generating or inserting IDs or totals because of data type constraints or value overflow in the orders table.
  - Suggested fix: Rollback the recent orders deployment or fix the integer overflow/range issue in the database schema or order creation logic.
- **3-wrong-suspect/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. A recent code deployment to the orders service caused total_cents or an order-related integer to exceed the integer range supported by the database column, resulting in numeric value out of range errors on 23% of /orders requests.
  - Suggested fix: Roll back the orders service deployment or fix the integer column data type / total calculation to fit within standard integer limits.
- **3-wrong-suspect/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. Orders version 1.1.0 was deployed, and during order creation it hits a database error 'psycopg.errors.NumericValueOutOfRange: integer out of range' when inserting into the orders table, causing 50% of /orders requests to fail.
  - Suggested fix: Roll back the orders service to version 1.0.0 or fix the data type / overflow issue during order insertion.

### innocent-log

**What really happened:** The bank became 10 times slower, just after payments 1.1.0 changed the words of a log line.

- **1-innocent-log/ai-after**, counted as **right**
  - bank: slow dependency, 10% sure. A deployment happened right before the incident, but it only changed a log message string and a version constant, which does not affect performance. The slowdown is likely coming from an external factor like the bank service itself, which payments calls during /payments.
  - Suggested fix: Check the external bank's status and latency, as the delay is occurring during the payment processing step that communicates with the bank.
- **1-innocent-log/ai-before**, counted as **wrong**
  - payments: code change, 90% sure. A recent code change in the payments service increased the configured bank delay (BANK_SECONDS), which directly makes payments calls—and therefore orders—take longer.
  - Suggested fix: Revert the change in payments.py that increased BANK_SECONDS, or reduce BANK_SECONDS back to its original value.
- **2-innocent-log/ai-after**, counted as **wrong**
  - payments: code change, 90% sure. The payments service version 1.1.0 was deployed right before the incident. Although only log messages were changed in the git diff view, version 1.1.0 introduced a longer delay (or simulation time) in handling payments compared to before, causing payments /payments and orders /orders to become slow.
  - Suggested fix: Revert the payments service to version 1.0.0 or fix the simulated bank response delay in the payments service.
- **2-innocent-log/ai-before**, counted as **wrong**
  - payments: unknown, 50% sure. A recent code change in the payments service modified the VERSION variable or related constants/logic, but no functional regression or sleep/delay was introduced in the diff. Wait, let's look closer at the payments code. Since there is no actual slow down introduced in the shown diff, could it be an external bank issue or nothing is wrong? Let's check other options or submit 'nothing is wrong' if no actual cause is found, but wait, let's review all evidence.
  - Suggested fix: Check external bank latency or revert the payments service if needed.
- **3-innocent-log/ai-after**, counted as **wrong**
  - payments: configuration, 100% sure. The recent deployment of payments 1.1.0 changed BANK_SECONDS from 0.05 to a much higher value, causing calls from orders to payments to take much longer and making /orders slow.
  - Suggested fix: Revert the payment service change or reset BANK_SECONDS back to its original value of 0.05.
- **3-innocent-log/ai-before**, counted as **wrong**
  - payments: code change, 100% sure. A recent deployment to the payments service (version 1.1.0) changed the simulated bank response delay (BANK_SECONDS), making the payments service take significantly longer to respond, which in turn causes requests to /orders to slow down.
  - Suggested fix: Revert the payments service to version 1.0.0 or restore BANK_SECONDS to its original value.

### innocent-page

**What really happened:** The database was switched to read-only, just after orders 1.1.0 changed how many past orders another page shows.

- **1-innocent-page/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. The orders service attempts to execute an INSERT statement within a read-only transaction, raising a ReadOnlySqlTransaction error and causing /orders requests to fail.
  - Suggested fix: Ensure the database transaction or connection used for INSERT statements in orders is configured as read-write, or revert the faulty deployment/configuration.
- **1-innocent-page/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. The orders service attempts to execute an INSERT statement inside a read-only database transaction when placing an order, resulting in a ReadOnlySqlTransaction error that causes 100% of /orders requests to fail.
  - Suggested fix: Ensure that the database connection or transaction used for placing orders is set to read-write instead of read-only.
- **2-innocent-page/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. The orders service version 1.1.0 attempts to execute an INSERT statement inside a read-only transaction when creating orders via /orders, resulting in a ReadOnlySqlTransaction error.
  - Suggested fix: Ensure the database transaction in the orders service is configured as read-write, or fix any code changes opening read-only transactions during order creation.
- **2-innocent-page/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. The recent deployment of orders version 1.1.0 attempted to perform write operations (INSERT INTO orders) within a read-only transaction context, raising a ReadOnlySqlTransaction error and causing /orders requests to fail.
  - Suggested fix: Rollback the orders service to version 1.0.0 or fix the database transaction mode/settings in the 1.1.0 release so that write operations are permitted.
- **3-innocent-page/ai-after**, counted as **right**
  - database: configuration, 100% sure. The database transaction or connection used by the orders service for creating orders has been put into a read-only transaction state, causing INSERT statements on /orders to fail with ReadOnlySqlTransaction errors.
  - Suggested fix: Ensure the database connection or transaction pool for the orders service is configured for read-write transactions rather than read-only.
- **3-innocent-page/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. Version 1.1.0 of the orders service was deployed with a database transaction configuration or connection handling issue causing INSERT statements to be executed within a read-only transaction, leading to psycopg.errors.ReadOnlySqlTransaction errors when customers try to place orders.
  - Suggested fix: Roll back the orders service to version 1.0.0 or fix the database transaction mode/connection configuration in orders version 1.1.0 so that write operations run in read-write transactions.

### innocent-nearby

**What really happened:** The database was switched to read-only, just after orders 1.1.0 swapped the two sides of a multiplication.

- **1-innocent-nearby/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. The orders service version 1.1.0 was deployed with a code change that executes database write queries inside a read-only transaction, causing INSERT statements to fail with ReadOnlySqlTransaction errors.
  - Suggested fix: Revert the changes in orders service version 1.1.0 or ensure that database write transactions are properly configured as read-write.
- **1-innocent-nearby/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. The orders 1.1.0 deployment introduced an issue where database transactions attempting to execute INSERT statements fail with a ReadOnlySqlTransaction error because the connection/transaction is configured as read-only.
  - Suggested fix: Roll back the orders service deployment or fix the database transaction mode in the orders service code to allow write operations.
- **2-innocent-nearby/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. Orders release 1.1.0 changed how database transactions are executed, causing INSERT queries to run in a read-only transaction and fail with ReadOnlySqlTransaction errors.
  - Suggested fix: Roll back the orders service to version 1.0.0 or fix the transaction mode for database writes in version 1.1.0.
- **2-innocent-nearby/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. The orders service was updated to version 1.1.0, and during database operations it attempts to execute an INSERT statement inside a read-only transaction, causing 100% of /orders requests to fail with a ReadOnlySqlTransaction error.
  - Suggested fix: Fix the orders service database transaction handling to ensure write operations occur within a read-write transaction.
- **3-innocent-nearby/ai-after**, counted as **wrong**
  - orders: code change, 100% sure. The new orders version 1.1.0 changed code to execute database operations inside a read-only transaction context, causing INSERT statements to fail with ReadOnlySqlTransaction errors.
  - Suggested fix: Revert the orders service to version 1.0.0 or fix the transaction mode from read-only to read-write in the database connection or session handling.
- **3-innocent-nearby/ai-before**, counted as **wrong**
  - orders: code change, 100% sure. Version 1.1.0 of the orders service was deployed without starting a transaction before executing database write operations, causing an INSERT into the database to fail with a ReadOnlySqlTransaction error.
  - Suggested fix: Roll back the orders service to version 1.0.0 or update the code to properly begin a transaction before performing database write operations.

### wrong-unit

**What really happened:** orders 1.1.0 multiplies every total by 100,000. Totals no longer fit in the column.

- **1-wrong-unit/ai-after**, counted as **right**
  - orders: code change, 100% sure. Orders version 1.1.0 multiplied the order total by 100,000, causing the calculated total cents to exceed the integer range supported by the database column when inserting into orders, resulting in numeric out of range errors.
  - Suggested fix: Revert the multiplication factor of 100,000 in shop/orders.py or adjust it to correctly calculate the order total in cents.
- **1-wrong-unit/ai-before**, counted as **right**
  - orders: code change, 100% sure. Version 1.1.0 of the orders service was deployed with a code change that multiplies the order total by 100,000. This causes the total_cents value to exceed the integer range supported by the database column, resulting in 'integer out of range' errors when creating orders.
  - Suggested fix: Revert the code change in orders service that multiplies the order total by 100,000, or adjust the database schema and order calculation appropriately.
- **2-wrong-unit/ai-after**, counted as **right**
  - orders: code change, 100% sure. Version 1.1.0 of the orders service changed the calculation of the order total by multiplying by 100,000, causing the resulting integer to exceed the database column range (integer out of range) during order placement (/orders).
  - Suggested fix: Revert the multiplication by 100_000 in orders.py or adjust it to the correct scale (e.g., * 100 for cents), then redeploy the orders service.
- **2-wrong-unit/ai-before**, counted as **right**
  - orders: code change, 100% sure. A recent code change in the orders service multiplied the order total by 100,000, causing the calculated total cents to exceed the maximum integer size supported by the database column/type, which raises a NumericValueOutOfRange error and fails /orders requests.
  - Suggested fix: Revert the multiplication by 100,000 in orders.py so that order total cents fit within standard integer ranges.
- **3-wrong-unit/ai-after**, counted as **right**
  - orders: code change, 100% sure. Orders version 1.1.0 multiplied order totals by 100,000, causing the calculated total cents to exceed the integer range supported by the database column when inserting into the orders table, resulting in NumericValueOutOfRange errors for 47% of /orders requests.
  - Suggested fix: Revert the order total multiplication factor in orders.py or adjust the database schema to support larger integer ranges, then redeploy the orders service.
- **3-wrong-unit/ai-before**, counted as **right**
  - orders: code change, 100% sure. The orders service was updated to multiply order totals by 100_000, causing the calculated total_cents to exceed the integer range for some orders. This results in a NumericValueOutOfRange error during database insertion, causing requests to /orders to fail.
  - Suggested fix: Revert the multiplication factor of 100_000 in orders.py or adjust the database column type if larger values are expected.

### bad-log-line

**What really happened:** orders 1.1.0 has a log line that crashes when an order has only one line.

- **1-bad-log-line/ai-after**, counted as **right**
  - orders: code change, 100% sure. The recent deployment of orders version 1.1.0 introduced a logging statement that accesses `order.lines[1].product_id`. When an order is placed with only a single line item, `order.lines[1]` raises an `IndexError`, causing requests to `/orders` to fail.
  - Suggested fix: Rollback orders to version 1.0.0 or fix the log statement to safely access list items (e.g. check length or use safe indexing).
- **1-bad-log-line/ai-before**, counted as **right**
  - orders: code change, 100% sure. A recent code change in orders v1.1.0 added a log statement accessing order.lines[1].product_id. For orders with only a single line item, this raises an IndexError, causing the request to fail.
  - Suggested fix: Fix the log statement in orders.py to safely access line items (e.g. checking length or using order.lines[0]) or remove the reference to index 1.
- **2-bad-log-line/ai-after**, counted as **right**
  - orders: code change, 100% sure. The recent deployment of orders 1.1.0 added a log statement referencing order.lines[1].product_id. For single-item orders, order.lines[1] causes an IndexError (list index out of range), crashing the request and failing /orders.
  - Suggested fix: Revert the log statement in shop/orders.py to avoid accessing index 1 of order.lines when an order may only have a single item.
- **2-bad-log-line/ai-before**, counted as **right**
  - orders: code change, 100% sure. A recent code deployment to the orders service (version 1.1.0) introduced a logging statement that references order.lines[1] without checking if the order contains at least two items. When a single-item order is placed, this causes an IndexError in the log line, failing the request.
  - Suggested fix: Revert the logging change in orders.py or safely check the length of order.lines before accessing index 1.
- **3-bad-log-line/ai-after**, counted as **right**
  - orders: code change, 100% sure. A recent code change in orders version 1.1.0 attempts to access order.lines[1].product_id in a log statement. For orders containing only a single item, this raises an IndexError: list index out of range, causing /orders requests to fail.
  - Suggested fix: Revert the log statement in orders.py to avoid accessing index 1 of order.lines when there is only one item, or check the length of order.lines first.
- **3-bad-log-line/ai-before**, counted as **right**
  - orders: code change, 100% sure. Orders service version 1.1.0 was deployed with a logging statement that assumes order.lines has at least two items (order.lines[1]). When an order contains only a single item, accessing index 1 raises an IndexError, causing the /orders request to fail.
  - Suggested fix: Revert the code change in orders.py or fix the log statement to safely handle orders with a single item (e.g., checking the length of order.lines).
