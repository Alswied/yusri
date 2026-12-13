# Yusri product base, Germany (as of 29 November 2026)

386,658 food and drugstore products sold in Germany, for Yusri's Market data import (Market data → import a file).
Each product is keyed by its barcode (EAN). A product with prices from several chains has one row per price, so the
file has 386,830 rows for the 386,658 products.

- **Almost no prices.** Only 3,634 products (just under 1 %) carry a price, 3,806 prices from 14 chains in all. The
  other rows are there to recognise a product by its barcode: name, brand, pack size, category.
- **Prices can be old.** Every price row carries its own date (2023 to 2026). Yusri marks old prices.
- **Offers: none.** The source's offer prices have no barcode and expired on 6 September 2026.
- **Names are German** where a German name exists (329,165). Otherwise English (47,180) or the original language
  (10,313). The column `name_language` says which.

## How it was cleaned

| Step | Rows |
|---|---:|
| Open Food Facts, country Germany | 427,232 |
| − wrong check digit or length | 6,900 |
| − in-store weighed-goods codes (13 digits, starting 21–29 or 02) | 21,853 |
| − dummy barcodes | 4 |
| − no usable name | 11,817 |
| **= products** | **386,658** |

Prices were taken only on an exact barcode match; the newest per chain and per kind.

## Known limits

- **Shop-internal codes remain.** Barcodes starting with 20 to 29 are reserved for a shop's own use and are not
  guaranteed to mean the same product everywhere. 21,684 of them are still in the file: 20,200 with 8 digits, 1,434
  with 13 digits (all starting 20) and 50 with 14 digits. 94 of the priced products are among them, mostly Lidl,
  ALDI and Norma own-label goods.
- **`name_language` is taken from the source** and can be wrong: some names marked `en` are Slovak.
- **Names, brands and categories are as contributed** to Open Food Facts and can contain mistakes.

## Sources and licence

This database is published under the **Open Database License (ODbL) 1.0**:
<https://opendatacommons.org/licenses/odbl/1-0/>. Its individual contents are under the Database Contents License
(DbCL) 1.0. Sharing and changing it are allowed, with attribution and under the same licence. The full texts are in
`LICENSE` and `LICENSE-CONTENTS` beside this file.

- **Products:** © Open Food Facts contributors, <https://world.openfoodfacts.org>, extract of 29 November 2026 via
  <https://huggingface.co/datasets/openfoodfacts/product-database> (ODbL 1.0 / DbCL 1.0).
- **Prices:** "German supermarket prices" by Loukas Theodosiou (loukesio), as of 30 August 2026,
  <https://github.com/loukesio/german-supermarket-prices> (ODbL 1.0). It contains Open Prices by Open Food Facts
  (<https://prices.openfoodfacts.org>, ODbL 1.0). Only the Open Prices rows were taken; the prices from
  dm-drogerie markt's product search were deliberately left out.

Brand and product names belong to their owners. No warranty is given for any of this data.
