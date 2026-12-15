# Factorial API pagination (Python)

`list()` returns one page: at most 100 records. `all()` and `paginate()`
read every page of a Factorial API list. To list all employees, call
`all()` or `paginate()`, never a bare `list()`.

The client is the `factorial-api-client` instance that the inherited
`factorial-sdk` module returns (`fcode-examples` §The base workspaces).

## The three list calls

Every Factorial API list endpoint uses cursor pagination, and every list
resource of the SDK has the same three calls:

| Call | Reads | Returns |
|---|---|---|
| `list(**filters)` | One page | The page object: the records in `.data`, the cursor in `.meta` |
| `paginate(**filters)` | Every page, one request at a time | A generator of records (`for ... in`) |
| `all(**filters)` | Every page | One `list` with every record |

```python
sdk = fcode.import_module("factorial-sdk")
factorial = sdk.create_factorial_client()

# List all employees: every page, as one list.
employees = factorial.employees.employees.all(only_active=True)

# Every page, one record at a time: no full list in memory.
for employee in factorial.employees.employees.paginate(only_active=True):
    row = employee.to_dict()  # records are SDK model objects

# One page only: the first 100 employees at most.
page = factorial.employees.employees.list(only_active=True)
page.data                 # the records of this page
page.meta.has_next_page   # True: the list has more records than this page
```

`paginate_async()` is the async generator with the same parameters; `await`
the call, then iterate it with `async for`.

## Pagination parameters

| Parameter | Where | Meaning |
|---|---|---|
| The endpoint's filters | `list`, `paginate`, `all` | Keyword arguments in snake_case (`ids`, `only_active`, `updated_at_gteq`, …). The helpers send them on every page |
| `limit` | `paginate`, `all` | Page size, records per request. The API maximum and default is 100; a larger or absent value counts as 100. It does not cap the total |
| `max_items` | `paginate`, `all` | Stops after this many records in total. The result is then cut on purpose: use it as a safety cap, not to read a full list |

```python
# 50 records per request, 500 records at most.
some = factorial.employees.employees.all(limit=50, max_items=500)
```

`list()` takes only the endpoint's filters. It accepts no `limit`, `after_id`
or `before_id`, so it always reads the first page and cannot reach the next
one. The API's cursor parameters are `after_id` (records after the cursor)
and `before_id` (records before it); `paginate()` and `all()` send `after_id`
themselves from `meta.end_cursor`, and nothing in the SDK sends `before_id`.

## The page: pagination `meta`

Each page carries `meta`: `has_next_page`, `has_previous_page`,
`start_cursor`, `end_cursor`, `total` (records in the whole list) and `limit`
(the page size applied). The API sorts by id, ascending.

`paginate()` and `all()` stop when `has_next_page` is false. A page that
fails raises; the helpers never return a partial list as if it were complete.

## Pagination rules

- **A list that can grow reads every page.** Employees, leaves, shifts,
  contracts and documents can pass 100 records in a company. A single
  `list()` there loses every record after the first page, with no error.
- **A single `list()` is correct only for one page on purpose**: a "latest N"
  view, or a filter that returns at most 100 records (for example at most 100
  `ids`).
- **Narrow with filters, not after the fact.** Pages are sequential: `all()`
  on 5,000 records sends 50 requests. Filter by ids, dates or
  `updated_at_gteq` where the endpoint has them.
- **Do not write a cursor loop**: `paginate()` is that loop.
- **A call to the Factorial API without the SDK** (the `fcode-code-validation`
  REUSE-01 exception) follows the same contract: `limit` up to 100, then
  `after_id` = `meta.end_cursor` while `meta.has_next_page` is true.
