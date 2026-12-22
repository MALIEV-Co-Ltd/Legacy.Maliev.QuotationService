# Frozen source dependency security successors

The Quotation validation, qualification bridge, and isolated Auth fixtures require three distinct historical ServiceDefaults source trees. Do not replace them with one moving branch or newer unrelated source. Each successor changes only the direct `Microsoft.Bcl.Cryptography` reference to 10.0.16, following the reviewed package-only backport 2ae77236d9c61dbe25b77693e5fd46e9c1867b65. Existing JWT/Identity pins and the corresponding CompatibilityContracts and Auth producer pins stay unchanged.

| Scope | Historical parent | Immutable successor | Project blob |
|---|---|---|---|
| validate | 628a99803f92e17da4dd587e40638d3828b3c59c | 83cb40af2fd6d6f8d1306bd9c3b9018a1d6ef054 | ddbea48957b62fbbc8ceb0e8dc011dfb154b1a72 |
| bridge | f72be151917cb3962380971418c187e3df563f8d | e400908e964adedba4d977ca9f24059e78dbe551 | 2e1b249901553afc97cea15790bd090323faae90 |
| isolated Auth | 5c5f9479313710fa576f83d3b396442997a2fcf4 | e7eaa50d6c9ad0ec7fb86f5550051b77a7c6e10c | 1b41a615b66eadcba240a6f35e7fc6563ef216b0 |

Each remote comparison was verified one commit ahead, zero behind, exactly one added package reference. Existing required workflow, native source and joined authority checks remain required; the previous vulnerable refs now fail the unchanged structural validator. Direct Quotation dependency fixes address the other restore advisories. Native restore, Release build, real fixture and all qualification evidence must pass on this exact successor before any merge. The publication gate and environment conditions remain unchanged; this is not a deployment authorization.
