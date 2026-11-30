# Retail Sales Data Warehouse

An end-to-end data engineering project that turns raw retail transactions into a SQLite warehouse and an interactive Power BI report. The sample covers four fictional stores and twelve months of sales in Egyptian pounds (EGP).

![Sample sales summary showing headline metrics, monthly sales, and sales by category and store](docs/sales-summary.png)

## How it works

1. **Extract** sales, products, and stores from the CSV files in [`data/raw`](data/raw).
2. **Transform** the sales rows in [Python](pipeline.py). The pipeline trims and normalizes IDs, validates dates, quantities, prices, discounts, and lookup IDs, then sets aside duplicates and rejected rows with their source row numbers and reasons.
3. **Load** the cleaned rows into a [SQLite star schema](sql/schema.sql). The pipeline builds the tables, checks foreign keys, and exports the warehouse tables as CSV files for Power BI.
4. **Report** on net sales, distinct orders, units sold, and average order value. The [Power BI project](powerbi/RetailSales.pbip) imports the warehouse exports with Power Query and calculates the metrics with DAX. Month and store slicers filter the report.

## Run the pipeline

From the repository folder, run the following with Python 3.12 or later. The sample inputs are included and the pipeline uses the Python standard library.

```bash
python pipeline.py
```

The pipeline creates `warehouse/retail.db`, `warehouse/skipped_sales.csv`, and four CSV exports in `warehouse/powerbi/`. Each run rebuilds the warehouse from the input files, so loading the same inputs twice produces the same results. Run `python data/generate_sample.py` to regenerate the fictional inputs.

To check the number of loaded lines directly in SQLite, run the command below. See [`sql/analysis.sql`](sql/analysis.sql) for the four queries used to check the report metrics and charts.

```bash
python -m sqlite3 warehouse/retail.db "SELECT COUNT(*) FROM fact_sales;"
```

## Open the Power BI report

1. Download or clone the entire repository and open `powerbi/RetailSales.pbip` in a current version of Power BI Desktop for Windows. Keep the `.Report` and `.SemanticModel` folders next to the `.pbip` file.
2. Select **Home → Refresh** to load the included sample snapshot. If Power BI asks for GitHub access, select **Anonymous** for the public CSV source.
3. To use your locally rebuilt warehouse, choose **Transform data → Edit parameters** and set `WarehouseFolder` to the absolute path of `warehouse/powerbi`. Apply the change and refresh. The bundled `powerbi/sample-data` folder can also be used as a local source.

The image above is a static summary generated from the SQLite query results. Use the Power BI project for interactive filtering.

## Warehouse model

The fact table has one row per order line. An order can contain multiple lines, so the order KPI counts distinct `order_id` values. The warehouse stores amounts as integer piastres and the report converts them to Egyptian pounds.

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : date_key
    dim_product ||--o{ fact_sales : product_id
    dim_store ||--o{ fact_sales : store_id
```

| Table | Contents |
| --- | --- |
| `fact_sales` | Order and line IDs, dimension keys, units, unit price, discount, and net sales |
| `dim_date` | Calendar date, year, and sortable year-month |
| `dim_product` | Product name and category |
| `dim_store` | Store name and city |

## Sample results

| Data quality | Rows | Sales metrics | Value |
| --- | ---: | --- | ---: |
| Input lines | 1,968 | Net sales | EGP 259,263.50 |
| Loaded lines | 1,955 | Orders | 1,005 |
| Duplicate lines | 7 | Units sold | 3,196 |
| Rejected lines | 6 | Average order value | EGP 257.97 |

December had the highest monthly net sales at EGP 31,888.60. Groceries led the four categories at EGP 81,625.95, and Alexandria Central led the four stores at EGP 94,868.20.
