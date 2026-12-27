# Release package withdrawals

On 26 December 2026 the owner requested withdrawal of all previous public release packages for [64U Manager](https://github.com/Harry64U/64U-Manager). Both GitHub Releases were returned to draft status. No release was deleted.

| Version | Withdrawn GitHub release assets | Preserved tag commit |
|---|---|---|
| v1.1.0 | Linux installer archive, Windows Setup, uploaded source archive and three checksum files | f19d1ec3649107b29513f5a34eed2a6ab79e6c30 |
| v1.1.1 | Linux installer archive, Windows Setup and two checksum files | fd4e3231205d28e218e59ceb442276bdd201c6d3 |

All ten uploaded assets were backed up privately and verified against the recorded GitHub SHA-256 digests before withdrawal. Release metadata, tagged source archives and a verified Git bundle were retained. Signed-out checks returned HTTP 404 for all ten former asset URLs and both release API endpoints. The public release list was empty. The README withdrawal notice was published in commit decaff9e01a052c80045b68b1e7dea1e5c9b8986.

Historical tags and source archives were preserved. The original CC0 dedications and third-party licenses remain in effect. This action cannot remove independently hosted copies or previous downloads.
