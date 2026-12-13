# Yusri data

Published datasets that [Yusri](https://github.com/Alswied/yusri) can import. They come from their own public
sources and stay under their own licences. **No family's data is here, and nothing is collected from anyone.**

Yusri never downloads anything by itself. You fetch a file from here, then import it in the app under
**Market data**, like any file you bring. You can remove it again under **Last imports**.

## The datasets

| Folder | What it holds | Licence |
|---|---|---|
| [`produkte-de-2026-11/`](produkte-de-2026-11/) | 386,658 food and drugstore products sold in Germany, keyed by barcode. 3,634 of them carry a price (3,806 prices, 14 chains, 2023–2026). No offers. 5.5 MB packed, 386,830 rows when unpacked. | ODbL 1.0, contents under DbCL 1.0 |

Each folder holds the data file, the dataset's own `LICENSE` (and `LICENSE-CONTENTS` where the contents have their
own), and a `SOURCE.md` saying where it came from, on what date, what it holds and what was taken out.

## What a row looks like

Three rows from the file, unchanged. The same barcode appears once per price; most rows have no price at all, and are
there to recognise a product by its barcode.

| barcode | name | name_language | brand | pack | category | market | price | kind | date | price_source |
|---|---|---|---|---|---|---|---|---|---|---|
| 3023260033424 | Schafskäse | de | Salakis | 180g | feta cubes | EDEKA | 1.99 | normal | 2026-04-14 | open-prices |
| 3023260033424 | Schafskäse | de | Salakis | 180g | feta cubes | Lidl | 2.19 | normal | 2026-03-05 | open-prices |
| 4000007013757 | Bio-Äpfel Gala Royal | de | Osiris | 1000 g | apples | | | | 2026-03-26 | |

## Share-alike

The product dataset is under the **Open Database License (ODbL) 1.0**. Anything filtered or cleaned out of an ODbL
source and published again stays ODbL, with attribution. These extracts are **not** Yusri's own data, and they are
never presented as such: `SOURCE.md` names every source, its link, its licence and the date of the extract.

## Why the data is not inside the app

It is published here on its own, beside its own licence. The Yusri repository stays small, and a change to a
source's licence or terms never has to wait for an app release.
