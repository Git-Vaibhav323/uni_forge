# Delivery-format enrichment — scorecard

Ground-truth rows scored: **2**

## Field-level accuracy

Scored over columns where either side has a value; the six passthrough
input columns are excluded because copying them is not enrichment.

| Outcome | Count | Share |
| --- | ---: | ---: |
| Exact match | 46 |  38.3% |
| Close (punctuation/symbol only) | 0 |   0.0% |
| Wrong value | 11 |   9.2% |
| Not produced (abstained) | 63 |  52.5% |

### Columns we got right

| Column | Exact | Close |
| --- | ---: | ---: |
| ATTRIBUTE_LABEL 1 | 2 | 0 |
| ATTRIBUTE_LABEL 10 | 2 | 0 |
| ATTRIBUTE_LABEL 11 | 2 | 0 |
| ATTRIBUTE_LABEL 12 | 2 | 0 |
| ATTRIBUTE_LABEL 13 | 2 | 0 |
| ATTRIBUTE_LABEL 14 | 2 | 0 |
| ATTRIBUTE_LABEL 2 | 2 | 0 |
| ATTRIBUTE_LABEL 3 | 2 | 0 |
| ATTRIBUTE_LABEL 4 | 2 | 0 |
| ATTRIBUTE_LABEL 5 | 2 | 0 |
| ATTRIBUTE_LABEL 6 | 2 | 0 |
| ATTRIBUTE_LABEL 7 | 2 | 0 |
| ATTRIBUTE_LABEL 8 | 2 | 0 |
| ATTRIBUTE_LABEL 9 | 2 | 0 |
| ATTRIBUTE_VALUE 13 | 2 | 0 |
| BRAND_NAME | 2 | 0 |
| Class | 2 | 0 |
| Classpath | 2 | 0 |
| Dept | 2 | 0 |
| Fine | 2 | 0 |
| Product Name | 2 | 0 |
| SKU - MY_PART_NUMBER | 2 | 0 |
| ATTRIBUTE_VALUE 14 | 1 | 0 |
| MANUFACTURER_NAME | 1 | 0 |

### Columns we got wrong

| Column | Wrong |
| --- | ---: |
| INVOICE_DESC | 2 |
| LONG_DESC1 | 2 |
| MOBILE_DESC | 2 |
| RETAIL_DESC | 2 |
| SHORT_DESC | 2 |
| MANUFACTURER_NAME | 1 |

### Columns the truth fills and we abstain on

43 columns, 63 cells.

| Column | Missed |
| --- | ---: |
| ATTRIBUTE_LABEL 15 | 2 |
| ATTRIBUTE_UOM 12 | 2 |
| ATTRIBUTE_UOM 4 | 2 |
| ATTRIBUTE_UOM 5 | 2 |
| ATTRIBUTE_UOM 9 | 2 |
| ATTRIBUTE_VALUE 1 | 2 |
| ATTRIBUTE_VALUE 10 | 2 |
| ATTRIBUTE_VALUE 12 | 2 |
| ATTRIBUTE_VALUE 15 | 2 |
| ATTRIBUTE_VALUE 4 | 2 |
| ATTRIBUTE_VALUE 5 | 2 |
| ATTRIBUTE_VALUE 6 | 2 |
| ATTRIBUTE_VALUE 8 | 2 |
| ATTRIBUTE_VALUE 9 | 2 |
| Actual Image (Yes/No) | 2 |
| MFR URL | 2 |
| PART_NUMBER | 2 |
| Product Image | 2 |
| Specification Sheet | 2 |
| With | 2 |
| ATTRIBUTE_UOM 10 | 1 |
| ATTRIBUTE_VALUE 11 | 1 |
| ATTRIBUTE_VALUE 3 | 1 |
| Alternate Image 1 | 1 |
| Alternate Image 2 | 1 |
| …18 more | |

## Character-limit compliance

| Result | Count | Share |
| --- | ---: | ---: |
| Within limits | 8 | 100.0% |
| Over maximum | 0 |   0.0% |
| Under minimum | 0 |   0.0% |

## Coverage across the raw feed

Rows processed: **1000**

| Measure | Count | Share |
| --- | ---: | ---: |
| Classified | 912 |  91.2% |
| Manufacturer resolved | 895 |  89.5% |
| Brand resolved | 902 |  90.2% |
| MOBILE_DESC built | 912 |  91.2% |
| INVOICE_DESC built | 912 |  91.2% |
| SHORT_DESC built | 912 |  91.2% |
| LONG_DESC1 built | 912 |  91.2% |
| RETAIL_DESC built | 912 |  91.2% |

Mean column fill: **10.8%** of 252 columns.

| Row status | Count | Share |
| --- | ---: | ---: |
| enriched | 413 |  41.3% |
| partial | 396 |  39.6% |
| needs_review | 103 |  10.3% |
| unclassified | 88 |   8.8% |

Character-limit violations across the feed:

- MOBILE_DESC: 438 rows (43.8%)
