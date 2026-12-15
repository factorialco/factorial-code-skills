# Factorial API pagination (JavaScript)

`list()` returns one page: at most 100 records. `all()` and `paginate()`
read every page of a Factorial API list. To list all employees, call
`all()` or `paginate()`, never a bare `list()`.

The client is the `@factorialco/api-client` instance that the inherited
`factorial-sdk` module returns (`fcode-examples` §The base workspaces).

## The three list calls

Every Factorial API list endpoint uses cursor pagination, and every list
resource of the SDK has the same three calls:

| Call | Reads | Returns |
|---|---|---|
| `list(options)` | One page | `{ data: { data, meta } }`: the records in `data.data`, the cursor in `data.meta` |
| `paginate(options)` | Every page, one request at a time | An async iterator of records (`for await`) |
| `all(options)` | Every page | A promise of one array with every record |

```javascript
const { createFactorialClient } = fcode.import("factorial-sdk");
const factorial = createFactorialClient();

// List all employees: every page, as one array.
const employees = await factorial.employees.employees.all({
  query: { only_active: true },
});

// Every page, one record at a time: no full array in memory.
for await (const employee of factorial.employees.employees.paginate({
  query: { only_active: true },
})) {
  // ...
}

// One page only: the first 100 employees at most.
const { data: page } = await factorial.employees.employees.list({
  query: { only_active: true },
});
page.data;                // the records of this page
page.meta.has_next_page;  // true: the list has more records than this page
```

## Pagination parameters

| Parameter | Where | Meaning |
|---|---|---|
| `query` | `list`, `paginate`, `all` | The endpoint's own filters (`"ids[]"`, `only_active`, `updated_at_gteq`, …). The helpers send them on every page |
| `limit` | `paginate`, `all`: top level. `list`: inside `query` | Page size, records per request. The API maximum and default is 100; a larger or absent value counts as 100. It does not cap the total |
| `maxItems` | `paginate`, `all`: top level | Stops after this many records in total. The result is then cut on purpose: use it as a safety cap, not to read a full list |
| `after_id` | `list`: inside `query` | The cursor: the API returns the records after it. `paginate()` and `all()` set it themselves from `meta.end_cursor`; do not pass it to them |
| `before_id` | `list`: inside `query` | The API returns the records before this cursor. The SDK helpers only read forward and never send it |

```javascript
// 50 records per request, 500 records at most.
const some = await factorial.employees.employees.all({
  limit: 50,
  maxItems: 500,
});
```

`limit`, `after_id` and `before_id` work at runtime but are not in the SDK's
typed `query`; a TypeScript-aware editor may flag them.

The top-level `limit` of `paginate()` and `all()` needs
`@factorialco/api-client` 3.0.0 or later, which the base workspaces provide.
On 2.x it is ignored and every page holds 100 records.

## The page: pagination `meta`

Each page carries `meta`: `has_next_page`, `has_previous_page`,
`start_cursor`, `end_cursor`, `total` (records in the whole list) and `limit`
(the page size applied). The API sorts by id, ascending.

`paginate()` and `all()` stop when `has_next_page` is false. A page that
fails throws; the helpers never return a partial list as if it were complete.

To page by hand, pass the previous page's `end_cursor` as `after_id` until
`has_next_page` is false. Prefer `paginate()`: it is that loop.

```javascript
let afterId;
do {
  const { data: page } = await factorial.employees.employees.list({
    query: {
      only_active: true,
      limit: 100,
      ...(afterId && { after_id: afterId }),
    },
  });
  // use page.data
  afterId = page.meta?.has_next_page ? page.meta.end_cursor : undefined;
} while (afterId);
```

## Pagination rules

- **A list that can grow reads every page.** Employees, leaves, shifts,
  contracts and documents can pass 100 records in a company. A single
  `list()` there loses every record after the first page, with no error.
- **A single `list()` is correct only for one page on purpose**: a probe
  (`query: { limit: 1 }`), or a filter that returns at most 100 records (for
  example at most 100 `"ids[]"`).
- **Narrow with `query`, not after the fact.** Pages are sequential: `all()`
  on 5,000 records sends 50 requests. Filter by ids, dates or
  `updated_at_gteq` where the endpoint has them.
- **Do not write a cursor loop** when `paginate()` or `all()` fits.
- **A call to the Factorial API without the SDK** (the `fcode-code-validation`
  REUSE-01 exception) follows the same contract: `limit` up to 100, then
  `after_id` = `meta.end_cursor` while `meta.has_next_page` is true.
