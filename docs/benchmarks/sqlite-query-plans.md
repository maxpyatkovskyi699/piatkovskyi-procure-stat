# SQLite query plan comparison

Database: `procure_stat.db`
## Before adding procurement indexes

- `procurements` rows: 118
- `users` rows: 2
- `watchlist` rows: 0

### Filter by company

```text
(5, 0, 223, 'SCAN procurements USING INDEX sqlite_autoindex_procurements_1')
```

### Filter by category

```text
(5, 0, 223, 'SCAN procurements USING INDEX sqlite_autoindex_procurements_1')
```

### Filter by company and category

```text
(5, 0, 223, 'SCAN procurements USING INDEX sqlite_autoindex_procurements_1')
```

### Sort by amount

```text
(4, 0, 216, 'SCAN procurements')
(20, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```

### Watchlist JOIN

```text
(6, 0, 63, 'SEARCH w USING INDEX ix_watchlist_user_id (user_id=?)')
(11, 0, 46, 'SEARCH p USING INDEX sqlite_autoindex_procurements_1 (id=?)')
(27, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```

### Group by company

```text
(8, 0, 216, 'SCAN procurements')
(10, 0, 0, 'USE TEMP B-TREE FOR GROUP BY')
(50, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```

## After adding procurement indexes

### Filter by company

```text
(5, 0, 61, 'SEARCH procurements USING INDEX ix_procurements_company (company=?)')
(24, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```
### Filter by category

```text
(5, 0, 61, 'SEARCH procurements USING INDEX ix_procurements_category (category=?)')
(24, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```
### Filter by company and category

```text
(5, 0, 61, 'SEARCH procurements USING INDEX ix_procurements_category (category=?)')
(26, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```
### Sort by amount

```text
(5, 0, 224, 'SCAN procurements USING INDEX ix_procurements_amount_id')
```
### Watchlist JOIN

```text
(6, 0, 63, 'SEARCH w USING INDEX ix_watchlist_user_id (user_id=?)')
(11, 0, 46, 'SEARCH p USING INDEX sqlite_autoindex_procurements_1 (id=?)')
(27, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```
### Group by company

```text
(8, 0, 210, 'SCAN procurements USING COVERING INDEX ix_procurements_company')
(42, 0, 0, 'USE TEMP B-TREE FOR ORDER BY')
```
