# Experimental Mac distribution policy

64U Manager for Intel and Apple Silicon Macs is distributed as source for volunteer testing. Linux and Windows remain officially supported. Neither Mac architecture has passed physical verification.

## No paid services

The project uses no paid Apple Developer Program membership, paid signing or notarization service, rented build machine or recurring development or distribution subscription for this kit. No purchase, developer account or subscription is required to participate. Use a Mac you already have access to. If any step requests payment, stop and report it.

## What the local build does

The [installer](README.md) uses the Mac's own tools to create a Finder launcher. It applies a local ad hoc signature for integrity checks. This does not verify the publisher. The project supplies no Developer ID signed or Apple-notarized Mac application. The installer creates its own Python environment. Optional SFTP and vault packages are downloaded only if selected.

Compare the ZIP checksum against a value provided separately by a trusted project contact. A checksum alone cannot prove who created a download. Do not run untrusted code.

## If macOS blocks installation

Some Macs or managed environments may prevent the installer, diagnostic tool or launcher from running. Stop there. Do not remove quarantine attributes, disable Gatekeeper or weaken security policies. You can still [report a blocked installation](VOLUNTEER-TESTS.md) without running any tool. Include the macOS version, processor type and redacted warning.

We welcome successful installation reports, working features and unexpected behavior. Testing does not automatically change the experimental status or authorize publication.
