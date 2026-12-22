Real IVASS pages saved with `save_ivass_samples.py` go here, so that the parsers are tested on
the real markup. `tests/synthetic_site.py` tests the pipeline logic on generic markup.

`pdftext/`: text of real IVASS PDFs (regulations and provvedimenti, 1998-2026) as extracted by
pypdfium2, pages separated by a form feed. Long consolidated texts are cut after article 4.
`pdf/`: one real PDF (Provvedimento ISVAP n. 844/1998), to test the PDF text extraction itself.
These are official acts published by IVASS on https://www.ivass.it/.
