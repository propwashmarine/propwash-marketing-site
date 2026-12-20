# Site content written by the WAKE website crew

- `work/<slug>.json`: one finished job (Portfolio builder). Fields: title, boat, city_slug (boca-raton, delray-beach, deerfield-beach, pompano-beach, lighthouse-point, fort-lauderdale, palm-beach, jupiter, stuart), date (YYYY-MM-DD), services [..], summary (1 sentence), body [paragraphs, **bold** and [links](/path/) allowed], images [{src: "assets/work/<slug>/1.jpg", alt}], optional meta_description, instagram_url.
- `blog/<slug>.md`: one article (Blog writer). Front matter: title, description, date, optional hero (assets path), hero_alt, draft: true to hold it back. Body in Markdown (## and ### headings, paragraphs, - lists, bold, italic, links).
- Photos go in `assets/work/<slug>/`, resized to 1600px on the long side, JPEG quality ~82.

Run `python3 build_content.py` to build the pages (no media drive needed). `build_live.py` also runs it at the end.
