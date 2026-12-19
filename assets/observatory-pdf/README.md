# Asset del report PDF

Manrope proviene dal font variabile locale del template Opera+ (SIL OFL 1.1, licenza in observatory/OFL-Manrope.txt). Il marchio scuro trasparente proviene dall'originale fornito per il report.

Per rigenerare pdf-assets-manrope-v2.js servono Python, fonttools con supporto WOFF2 e Pillow.

```sh
python scripts/build_observatory_pdf_assets.py assets/observatory-pdf/manrope-variable.woff2 assets/observatory-pdf/opera-plus-dark.webp
```

I font statici sono incorporati nel PDF come TrueType. Il logo conserva i pixel originali e la trasparenza con compressione senza perdita.
