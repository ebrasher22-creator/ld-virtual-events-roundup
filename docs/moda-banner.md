# Independent Moda banner operation

Run independently after the direct editorial handoff is ready. `python scripts/moda_banner.py` retrieves the dated package with the existing reader. It verifies source lineage, freshness, both fingerprints and the article contract. The banner count and up to four ranked themes come from included events. One supported theme is sufficient. With no supported themes, clear the template topic text and retain the footer and logo. Never add filler topics. Jarvis output and attachment status play no part. If the package or evidence fails verification, stop the banner operation. The article remains available through its normal delivery.

For a supervised review only, pass `--review-fixture <file>`. This verifies the archived article against its own recorded time and checks its source ancestry against protected main. Review output carries its own canvas name and is never a current publication result.

## Connector sequence

1. Authenticate with the existing Moda connector. Read template `cvs_2D439EHCSK8C287DPP1VJ37N3S` and verify the one-page 1920 × 1080 design. Use the existing brand binding from the template. Before unattested writes, confirm the intended storage location and access.
2. Use the full package checksum in the generated canvas name. Search Moda for the source identity and match the exact canvas name. If the manifest shows a complete matching export, return it. If the canvas exists without a completed manifest, read it and report the incomplete state before resuming on that same canvas. Stop if multiple exact matches exist. An updated package checksum produces its own version.
3. If no copy exists, use the connector's `canvas_create(template_canvas_id=…, name=…)` with stable arguments and no repeat token. The connector reuses an identical creation request. Persist its returned ID before editing. Never target the master during a write.
4. Save fresh page DSL from `canvas_read` on the clone. Run the same metadata command with `--edit-page <file>`. Submit its program using `canvas_edit`, with the observed revision and screenshot enabled. Empty output means the three dynamic values already match. Inspect the final screenshot for fit and branding before proceeding. Do not alter static layers.
5. Export via `export(format="png", page=1, pixel_ratio=1)`. Download the result while the link is live, verify 1920 × 1080 and record SHA-256. Record phase, source checksum, canvas ID, editor URL and durable export location in the manifest. Confirm that the PNG itself is accessible before reporting delivery. Recover incomplete delivery by re-exporting the existing canvas and checking its content against the verified metadata. Do not store signed URLs in version control.

## Delivery and operational readiness

The RW51 review used the authenticated Moda connector in Codex. Search, template cloning, selective rich-text edits, screenshot and export succeeded at zero metered credits. The [review manifest](../reports/rw51-moda-banner-manifest.json) records the resulting canvas and PNG checksum. The PNG was downloaded to the Cloud workspace. That workspace copy is independent of the signed export link but may be lost when the workspace is removed.

For durable unattended delivery, approve a repository asset path or another already-authorized repository with suitable visibility. Use a protected review PR to add exactly this pair in a single commit after the owner explicitly approves public visibility:

```text
banners/<roundup_identifier>/<verified_package_id>/banner.png
banners/<roundup_identifier>/<verified_package_id>/manifest.json
```

Validate the roundup identifier and full package ID against the direct reader. The manifest records those keys, the source and handoff commits, Moda canvas ID and editor URL, PNG dimensions and SHA-256, and generation status and warnings. Recompute the checksum from the committed PNG on readback. If both files exist and match, reuse them. If either is missing or differs, stop and investigate rather than overwrite. A different verified package takes a new path. Never commit signed export URLs. Use the resulting immutable commit URL for downloads. GitHub Actions artifacts alone expire according to repository retention settings. A lost or expired download can be recovered by re-exporting the existing canvas. No durable remote destination was selected or written by this review.

Recommended execution after approval is a separate banner task with verified access to GitHub, the Moda connector and durable storage. Run it only for a verified current package, record its status independently, and keep banner failure outside Jarvis delivery. Current Jarvis history and invocation options do not expose a read-only connector probe, so scheduled Moda access is unverified. Until an isolated native test succeeds, use this supervised connector flow. Do not enable an unattended task based on development-session access.
