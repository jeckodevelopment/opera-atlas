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

## Phase 2: acquisition and optimized review bundle

The independent **Prepare Atlas media library** workflow runs after merge and daily.
It restores a rolling GitHub Actions cache (evictable; a cache miss rebuilds from
sources), skips unchanged verified entries for seven days, and attempts up to 1000
candidates within a 20-minute acquisition budget. Previously accepted records
must pass a new rights check after expiry; failures are not included in the bundle.
A fresh output directory contains SHA-256 named WebP files, a provenance manifest,
and separate rights and acquisition reports. Pillow validates dimensions, format,
decoding and animation status; only licenses that allow adaptation are admitted.
Repeated inputs reuse cached encoded bytes. Review bundle is a workflow artifact,
not a live site publication. No SFTP credentials or deploy are used by this job.

Next release gate: inspect actual acquisition totals and unresolved rights,
then wire the validated bundle into the existing incremental SFTP deployment,
frontend/SEO and Joomla with local fallback. GitHub cache is not an authoritative
long-term archive; production deployment will need a durable last-known-good
asset policy and must not delete assets on an incomplete acquisition.

## Recovery after first live acquisition

Run 46209414184 produced 103 ready WebP assets, with 119 HTTP errors, one
validation error, twenty rights-review cases and two invalid raster decodes.
Phase 3 records the HTTP status and stage (API or binary acquisition), requests
a 960-pixel Commons rendition and falls back to the same rights-verified original
only when its reported format and size meet the raster policy. Redirects remain
restricted to the exact allowed HTTPS hosts. Transient requests receive a bounded
retry; permanent failures do not. Decoding is checked before staging, including
cached images. Source SHA-1 or timestamp is recorded to detect replacement at
the same URL on periodic revalidation. Legacy cache records lacking this
revision are rechecked once. Rights policy remains unchanged.

## Phase 4: durable media library

The successful main-branch acquisition workflow promotes its trusted artifact to
a separate data-only Git branch, `atlas-media-library`. It is independent of
expiring Actions caches and artifacts. Git sends content changes only. Every
promoted asset is checked against its manifest, rights review, license, SHA-256
and decoded raster. A failed or empty acquisition cannot replace the archive.
Temporary unavailable/unattempted entries retain the last verified image for
up to 30 days after its last rights check; explicit rights rejection withdraws
the reference immediately. Unreferenced previously managed assets are removed
from the branch's current tree (not from Git history). A suspiciously small
inventory fails closed. No production deployment is triggered by this job.
The next gate is consumption of this authoritative branch by every SFTP release,
then local frontend, SEO and Joomla references and browser audit.

## Phase 5: residual review before the single cutover

Baseline artifact 15288968621: 47 unresolved Commons files (21 license,
20 restrictions, 1 author, 5 invalid raster) and 52 external URLs:
32 work artwork, 11 composer editorial, 4 venue, 3 program, 2 verified
composer registry entries. No OVH deploy or frontend switch until review.
The new residual-audit.json contains each source, origins, reported license
metadata and restriction flags, candidate alternatives, and the original
external registry evidence. No external record is approved automatically.
Sanbàpolis is already local; Palermo municipal CC BY is a pinned candidate
subject to third-party exclusions; Provenzale's PDF-page image needs a
page-specific document acquisition; editorial press and integrity-restricted
images require separate permission/alternative or local placeholder.
Five source-reviewed alternative Commons images are queued (Arena, Bolzano,
Catania, Fenice, Bellini); no canonical reference changes yet. Even a staged
alternative must be reviewed for exact identity and attribution.

## Phase 6 — Atlas noncommercial licensing

Atlas is free, cultural, noncommercial and advertising-free. The Atlas-only
policy admits PD, CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA, CC BY-ND
and CC BY-NC-ND with matching canonical license evidence. NC and SA conditions
remain attached to assets; ND originals are preserved byte-for-byte and
validated. The generic Joomla verified_image policy is not broadened.
Historical anonymous documents are admitted only with combined territorial
public-domain evidence and no other restriction; unknown attribution is
explicitly recorded. Wikimedia Commons generally excludes NC/ND-only media;
external sources must be reviewed individually. Site-specific permissions
must not automatically imply public Git redistribution. Quirinale permits
public-interest noncommercial reproduction with integrity and source credit;
Palermo generally applies CC BY 4.0 excluding third-party content. Those
external cases still require a separate pinned source acquisition workflow.
Credits: existing footer link on every page; no card overlays; detailed
image attribution below images on detail pages; full generated credits page.
No OVH deployment or frontend switch yet. One final cutover after residual audit.

## Phase 7 — upstream request budgeting

Run 46213697207 was rate-limited (150 HTTP 429); archive retained all 207 assets.
Commons metadata queries now batch up to ten exact file titles, respecting
normalized titles and redirects without mixing rights metadata. One second
between metadata batches, no immediate retry on HTTP 429, and a circuit breaker
for API or image download throttles. Retry-After is respected with a minimum
15-minute persisted cooldown; the next run resumes unattempted files. Missing
or incomplete batch responses never become rights approvals. Prioritize unresolved
files ahead of previously verified ones; preserve explicit prior rights-review
decisions on unattempted records. A transient incomplete bundle never withdraws
a previously verified asset within the archive grace period. No production cutover.

## Phase 8 — pinned institutional sources

Reviewed 2026-11-29: the Palermo municipal press-office article about the
3 January 2024 delivery of La sirena di Palermo links directly to the exact
registry JPEG. Municipal legal terms grant CC BY 4.0, except third-party
content; the article identifies the municipal press office and no separate
photo credit. The exact pre-existing reviewed record is permitted in the
public media archive, with source and rights URL; no general domain approval.
https://www.comune.palermo.it/note-legali/
The Quirinale navigation guide authorizes noncommercial public-interest
information use with integrity and attribution. The exact Sollima registry
asset is checked in memory only: no public Git binary, cache or artifact copy.
https://www.quirinale.it/it/pagine/guida-navigazione
A later release step must handle site-only originals separately, with explicit
scope and no transformation. Neither operation changes live URLs or OVH.
Other press and third-party images remain pending individual review.

## Phase 9 — historical alternatives for external artwork

Six external artwork URLs have exact work-ID-bound Commons candidates: Boris
Godunov (Bilibin historical programme), L'occasione fa il ladro, Il viaggio a
Reims and La scala di seta (historical title pages), Le Siège de Corinthe
(1826 costume design), La vedova allegra (state archive document).
Four more candidates for unresolved Commons works: La traviata, Stiffelio,
Pagliacci and Samson et Dalila. Source pages reviewed for subject identity;
acquisition still requires the existing rights gates. An acquired alternative
does not authorize copying the original external image and must be presented
as historical material, not as a current production image. Residual audit
now counts ready alternatives separately. No frontend changes or deployment.

## Phase 10 — reviewed venue and composer sources; damaged raster alternatives

2026-11-29: Antonio Cericola's own portrait explicitly released worldwide
by its author under PD-user (Commons revision 835564724); only that exact
file, author, URL, category and PD status are admitted. TeatroVerdi.jpg
(Trieste) source explicitly names Luigi Perrella and OTRS #2006010910003021,
CC BY-SA 3.0; exact reviewed author fallback, no blanket category bypass.
The Politeama Greco venue photograph has source attribution Regione Puglia /
viaggiareinpuglia.it CC BY 4.0 on the exact Salento Sagre Eventi page.
Pinned venue ID, source, URL, attribution and license are required.
Alternative libretto/score scans for the four failed raster files and
an alternative Trieste facade are queued. PWM Krauze items are archival
candidates, not approved portraits. The five bad raster files remain
rejected unless a genuine validated replacement is selected.
No changes to live imagery. Remaining external press rights are not inferred.

## Phase 11 — editorial resolution preview

The selection register consolidates 13 Commons alternatives and 5 external work-image alternatives already present in the durable archive. External replacements require an exact work ID in the current audit. A verified original always wins. The two Krauze documents remain candidates, not portraits. No automatic selection of unapproved candidates or remote fallback. A release-disabled preview is generated after archive validation; it includes per-source status and credits derived from the exact selected asset, including modification notices. Same bytes with different source credits are not silently merged. Missing assets remain unresolved. This preview is not deployed; the frontend and existing footer are unchanged.

## Phase 12 — exact historical rights review and Trento municipal image

Seven historical originals reviewed individually (Ariadne, Simon Boccanegra,
Die Entführung, Pagliacci, Otello, Jenufa, Nozze di Figaro). The evidence module
requires exact filename, author metadata, original source identity, historical
SHA-1 or reviewed upload revision, present PD status and no conflicting rights.
Download bytes must match the upstream original SHA-1; no modified rendition
is substituted for these exceptions. Other callers and generic Joomla policy
remain unchanged. Each rationale is recorded in the staged manifest. Sanbàpolis
is pinned to the exact photo on the Comune di Trento page, explicitly credited
Archivio Comune under CC BY 4.0; the prior local-reference guess was not enough.
Six new historical alternatives are selected conditionally on verified archive
availability. Original images retain priority. No deployment or live URL changes.

## Phase 13 — remaining Commons historical sources

Eight individually documented historical sources (seven originals and one existing Andrea Chénier alternative) added to the reviewed pin module. The Siberia score and Siegfried illustration are exact checksum-pinned, independently verified historical publications, not blanket Flickr permissions. Rights changes, nonmatching files, and other restrictions remain blocking. Source references are in each pin. No policy changes to contemporary photographs or generic Joomla reuse. The defective Piccinni and Vivaldi raster files remain unresolved; their complete historical PDF scans are possible future sources. Samuel Barber's LOC notice requests integrity and requires separate legal/territorial review; other modern photos remain blocked. No production deployment.

## Phase 14 — original libretto title pages from PDF scans

The exact Rome 1760 Piccinni and Venice 1716 Vivaldi PDF scans were visually checked: page 1 is the original title page in both. Only these explicit PDFs are admitted, with exact source and upload revision, current PD category/status, page count, size, and verified source SHA-1. Render page 1 to PNG via bounded Poppler, validate raster, optimize to WebP and record PDF/page provenance. No PDF is published. The preview selects the rendered title pages only when acquired. Added two candidate alternatives (Bologna 2014 Lady Macbeth, BnF 1912 Caruso in Fanciulla); subject, rights and archive checks still apply. No other modern photos or third-party materials approved. No deploy.

## Phase 15 — document validation diagnostics and Caruso alternative

Run 46260923112: both pinned PDFs failed the generic document identity/rights check before download; the Caruso/Bert photograph failed territorial PD license verification. Rechecked Commons file pages for the two PDFs: 60/62 pages, exact July 2021 upload revisions, combined PD-old-100-expired and PD mark, original attribution. Check failures now identify individual fields. Missing API pagecount is permitted only because pdfinfo must confirm exact page count and non-encrypted status after verified download and before bounded render. Either of the explicitly documented PD categories is sufficient for these two pinned sources, with all other checks retained. Page count persisted in manifest and validated during archive promotion. No unrelated PDF approval. For Fanciulla, select Enrico Caruso's own 1910 caricature of the premiere rehearsals, Commons public-domain mark; autograph score by Puccini is another candidate. Both are historical material, not a production photo. The original US-only White photograph and Bert photograph remain unresolved rights-wise. No deploy.
Sources: https://commons.wikimedia.org/wiki/File:Piccinni_-_La_buona_figliuola_-_libretto,_Rome_1760.pdf ; https://commons.wikimedia.org/wiki/File:Vivaldi_-_La_costanza_trionfante_-_libretto,_Venice_1716.pdf ; https://commons.wikimedia.org/wiki/File:La_Fanciulla_del_West_Caruso_Caricature.jpg ; https://commons.wikimedia.org/wiki/File:La_Fanciulla_del_West_Autograph_Score.jpg .

## Phase 16 — exact original URL diagnostics and outstanding Commons rights

Run 46261855680, artifact 15310905489: both PDF records explicitly failed only
`original_url`. Reviewed original-file links on both Commons file pages append
utm_campaign=index, utm_content=original, utm_source=commons.wikimedia.org.
Accept only that exact query tuple on the matching upload.wikimedia.org path;
never send those parameters in the download. All revision, checksum, size,
license, local page count and page identity checks remain. If the actual API
response differs, the next audit includes public host/path and query names
(no unknown query values) and exact diagnostic reason. Document diagnostics
are shown separately from the original image inventory.

Five non-document Commons cases remain unresolved, not approved for archive:
- Pears death in venice.jpg: PD-US-no notice for 1974 Tampa Tribune publication;
  no adequate evidence for Italian use.
- Photo Milan. Teatro alla Scala, 1956-57 season. Final scene of Dialogues of the Carmelites, opera by Francis Poulenc. 1957 - Touring Club Italiano 04 1998.jpg:
  VRT #2022090510003181 and CC BY-SA 4.0, TCI credit; permission template text
  explicitly mentions maps, photographer unknown. Confirm scope for this photograph
  before adding an exception.
- Portrait of Samuel Barber LCCN2004662567.jpg: LOC Van Vechten notice,
  author died 1964; integrity request and territorial rights need separate review.
- Ralph Benatzky (1884-1957).jpg: Commons PD-anon-70-EU, pre-1929 photo;
  evidence of first publication and US archive eligibility not established.
- Recueil. "Jeanne d'Arc au bûcher" de Paul Claudel - btv1b10507568d (31 of 52).jpg:
  BnF 1939 press clippings, PD-France only and no machine-readable author;
  do not assume public-domain status worldwide or identify it as a production photo.
Use no remote fallback; do not publish any of the above until adequate evidence
or an explicitly reviewed safe alternative is available. No production changes.

## Phase 17 — observed PDF URL mismatch and first external-source alternatives

Run 46262624356, residual-audit.json: both PDFs have the exact expected HTTPS
host and file path, no fragment, and query keys utm_campaign, utm_content,
utm_source; canonical_match was false because the assumed values did not match.
Instead of guessing analytics values, validate exactly those three unique names,
bound the query and reject control characters, then discard the whole query.
Only the immutable clean pinned endpoint is requested. Source/revision/checksum,
size, rights, page count and rendering checks remain unchanged. Regression
includes an acquisition fixture asserting the clean download URL.

Six external work-source replacements selected conditionally on acquisition and
exact work-ID matching: Lo schiavo di sua moglie (1993 Palermo scenery, CC BY-SA
4.0); Bona Sforza (historic portrait); Pinocchio (Mazzanti 1883); L'arca di Noè
(Hicks painting); Candide (Dambrun after Moreau); The Turn of the Screw (La Farge,
1898). Literary and subject illustrations explicitly do not depict a current
production. The La Farge scan has US publication evidence; if the existing
territorial rights gate rejects it, it remains pending. No external original
press photograph is authorized by these selections. Source URLs are recorded
in the candidate registry. The five modern Commons blockers remain open.
No change to live pages or OVH publication.

## Phase 18 — external civic and historical alternatives

Pisa municipal press-conference photograph for The Turn of the Screw: the exact official municipal article explicitly identifies Ufficio stampa and CC BY 1.0. The existing S3 URL is the underlying file in the article's image link. Pin work ID, image, source, provenance, credit and civic-photo kind; do not treat as stage photo or independently license the background poster. Atlas accepts CC BY 1.0; generic Joomla policy unchanged.
https://www.comune.pisa.it/Novita/Notizie/Turn-of-the-Screw-il-capolavoro-di-Britten-per-la-prima-volta-sul-palco-del-Verdi
Five external work alternatives: Leloir/Huyot 1894 Dumas illustration (quinto moschettiere, official theatre confirms inspiration); Greccio fresco (I salvatori della mezzanotte, city event confirms subject); Bastien-Lepage's Joan of Arc (Jeanne Dark); São Paulo 2017 Noce di Benevento CC BY-SA 4.0; Karlsruhe 1968 Pulcinella CC BY 4.0 (one work of double bill, not current staging). The same Joan painting is a conditional alternative to the unresolved Honegger clipping. All retain actual author/source/license and accurate historical caption.
Provenzale: preserve the existing explicitly labeled non-portrait document: render exact page 3 of the 1667 UNC/Internet Archive PDF, pinned upload revision 2020-10-27 03:21, 86 pages, SHA-1 verified against downloaded source. Commons PD US expired, printed in Italy in 1667 (independent historical PD basis); no general PD-US exception. Match exact composer ID and existing verified archival document in audit; no automatic replacement of a portrait with a document. No deployment.

## Phase 19 — Provenzale checksum and four source-related alternatives

Run 46264530606, artifact 15311199119: read residual-audit.json, Provenzale failed only restrictions. Commons oldid 1259820338 records 1667 publication, UNC Italian Opera Libretto Collection, Internet Archive identifier labisalbaoveroof20unse, 86 pages and SHA-1 23882879db263ee157fd88e9b227b4282b74ea29. Hidden categories include Files with no machine-readable author; this single metadata deficiency may be resolved by the existing documented printer attribution only for the exact reviewed digest. Other review categories and explicit Restrictions remain blocking. Tests assert changed checksum, deletion flag and actual restrictions reject.

Four alternatives are tied to the exact existing work IDs and source art: Pirandello portrait by Mario Nunes Vais (La vita nuda, based on Pirandello's plays); September 1927 published Akutagawa portrait (Note to a Friend, based on his texts); CC BY-SA 4.0 Svalbard polar bears (Piccolo Orso, ecological subject only); Hohenstein's 1900 Tosca act II design (L'esecuzione, contextual reference to Puccini's work). These are contextual illustrations, not production photographs or official posters; acquisition and archive gates remain mandatory. See original source pages in candidate registry and https://www.operaroma.it/spettacoli/la-vita-nuda/ ; https://davidlangmusic.com/music/note-to-a-friend/ ; https://teatroregioparma.it/spettacolo/piccolo-orso-e-la-montagna-di-ghiaccio/ ; https://www.fondazionepergolesispontini.com/eventi/lesecuzione-sotto-lo-sguardo-di-tosca-2/ .

Two venue blockers: https://www.turismoroma.it/it/page/copyright explicitly requires contacting the department before reproducing content elsewhere; Roma Capitale's general terms do not grant rights to third-party content. Do not copy the Teatro Nazionale institutional photograph. TP24 Tonino Pardo image explicitly reserves all rights; obtain authorization or own/CC image of exact venue, not a similarly named theater. No usable openly licensed portraits established for Sollima, Filidei or Solbiati in this search; Krauze Commons PWM files are archival documents, not portraits. Keep unresolved instead of copying press images or misidentifying people. No deployment.

## Phase 20 — residual rights register and durable preview

Record exact remaining sources requiring permission or a verified alternative in data/media-rights-pending.json. The planner exposes all actual unresolved sources, including unregistered new cases, separately from licensed assets. A rights register entry is not approval and never enables copying. Store the non-deploying resolution preview on the media-only branch alongside the manifest so future audits can read exact residuals without extracting temporary artifacts. No release activation; unresolved external images remain blocked pending permission or an expressly approved local fallback policy. No external outreach performed.

## Phase 21 — further licensed images, exact composer and programme identity

Reviewed original file pages: https://commons.wikimedia.org/wiki/File:EEG_piano_duel.jpg (Arbitrarily0, CC BY-SA 3.0, source caption explicitly names Orazio Sciortino and Richard Rentsch; documentary group photograph, not individual portrait); https://commons.wikimedia.org/wiki/File:1912_DerTod_in_Venedig.jpg (H.-P. Haack, CC BY-SA 3.0, first-edition binding of Mann's literary source); https://commons.wikimedia.org/wiki/File:Georg_Friedrich_H%C3%A4ndel_as_a_young_man.jpg (circa 1710 miniature, CC BY-SA 4.0); https://commons.wikimedia.org/wiki/File:Iltabarro-poster.jpg ; https://commons.wikimedia.org/wiki/File:Gioachino_Rossini_-_Il_signor_Bruschino_-_titlepage_of_the_libretto_-_Venice_1813.png ; https://commons.wikimedia.org/wiki/File:Santa_Maria_Maddalena_de%27_Pazzi_e_il_Crocifisso.jpg (Luca Giordano, PD). Infinito nero subject confirmed by https://www.trapanisi.it/trapani-al-teatro-pardo-lironia-de-lopera-forse-e-infinito-nero/ . Program artwork must match the exact program and component title; never present component artwork as official whole-program poster. Existing licensed archive entries are reused where available. Do not substitute Sollima's Ice-Cello promotional graphic (Trento CC BY 4.0 page) for a portrait: the image does not show a face. Current Rome and Trapani searches returned no verified open venue photographs; historic Supercinema photos require additional rights review. Other Barber images found are also Van Vechten works; Benatzky's plaque is not a portrait. No general composer-photo exception or deployment.


## Continuous operation after local cutover

Successful full/cached catalog and portrait workflows refresh the integration index. Its successful completion schedules media preparation; successful index or media preparation schedules an incremental SFTP release. The independent index-triggered release allows new catalog entities to be published even if image acquisition fails. All consumers read main and the validated durable archive; no media workflow triggers catalog reconciliation. A release regenerates its integration index from the same canonical snapshot. Newly verified portraits in the archive extend the reviewed composer registry without overriding site-specific editorial selections; absent images remain absent or use the local fallback. The existing archive's bounded last-known-good retention and explicit rights withdrawal remain unchanged. Pipeline observations include media workflow status and pending archive rights (not proof of live publication). Scheduled and manual runs remain recovery paths.

## Site-only work covers and actual delivery coverage (8 December 2026)

The 13 exact sources in `data/site-work-artwork.json` were selected by editorial decision for the nonprofit Atlas website. On the SFTP release path, `scripts.stage_site_work_artwork` reuses a validated local archive copy or the previously committed site-only copy, otherwise downloads the exact pinned source, validates and converts it to a proportional, uncropped WebP (maximum 1600 px). The actual bytes are held in temporary release staging and uploaded under content-addressed paths, never committed to the public media archive. Existing credits, provenance and any known license are retained; site-only use does not grant a redistribution license. The Joomla-facing index may expose the exact staged site-only work cover for editorial use on opera.plus, including Magazine. It preserves the rights and credit metadata and does not authorize redistribution or other domains. No remote browser image fallback is introduced. Existing protected composer/venue workflows are unchanged.

A release fails before upload when any canonical work lacks a valid local WebP, with per-ID diagnostics in the release log. Newly added works require approved local artwork before the next static deployment; editorial alternatives may be selected when a source is unavailable. The deploy workflow then checks every canonical ID in the public resolution registry, downloads its local WebP via HTTPS, and checks MIME, decode and content-addressed checksum. Only this public verification establishes effective coverage. The audit started with 141/154 WebP resolutions, even though the catalog manifest recorded 154/154 image references. The rejected remote-fallback branch was not merged. Issue #1039 remains open pending actual verification.


## Alias storici e distribuzione dei media delle sedi

Le foto locali già revisionate vengono materializzate offline dal registro
`data/reviewed-venue-media.json`. Un alias pubblico preesistente può essere
dichiarato nel registro con digest, attribuzione, licenza e descrizione;
non richiede una funzione di deploy né un controllo specifico per un teatro.
Per Sanbàpolis è archiviato il JPEG originale del Comune di Trento (CC BY 4.0,
1170×780), confrontato con la corrispondente versione WebP dell'archivio Atlas;
stessa fotografia, URL storico e crediti mantenuti. I file e le pagine
modificati vengono verificati dal normale deploy incrementale tramite digest.
Il deploy non ricontatta la fonte della foto.
