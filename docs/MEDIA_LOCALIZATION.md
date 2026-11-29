# Media localization — #919, phase 1

The inventory is read-only by default: `python -m scripts.stage_atlas_media`.
It scans venue, festival, composer, work and program feeds, legacy image-client
filenames and HTML image sources. External URLs without a confirmed Commons file
remain in a separate editorial-review queue. It is not a complete browser audit.

To stage a bounded batch outside the deployed tree:
`python -m scripts.stage_atlas_media --stage /tmp/atlas-media --limit 20`.
Persist that directory between batches. The Commons rights policy is reused from
the portrait pipeline; the synthetic identity passed to that policy is not
published and does not assert that an image depicts a person. Rights are
rechecked before cache reuse. Bytes are content-addressed, raster-only, bounded,
and not transformed. The manifest retains authors, source and license details.
The staging manifest is not a public serving manifest. Entries pending
revalidation or rejected by the rights policy must never be published.

## Remaining release gates

- Complete inventory including observatory, CSS, runtime paths and Joomla.
- Run live acquisition, inspect rights metadata, verify decoded raster dimensions
  and valid image content (signature checks are preliminary), resolve missing
  authors and explicitly licensed non-Commons assets.
- Add durable cache storage, bounded retry/fair scheduling, final serving manifest,
  local fallback and atomic SFTP publication before switching client and SEO URLs.
- Update integration index and Joomla consumers, preserve source links and credits.
- Browser audit and performance comparison after deployment. Do not change privacy
  statements or close #919 before that verification.

This phase does not change the website or publish downloaded assets.
