# Privacy and incident handling

Keep real inputs out of the [synthetic lab](documentation/DEMO.md). Saved assumptions reside in browser storage. Cloud transfers require the [source review](documentation/development/DEVELOPMENT_ENVIRONMENT.md). Never include owner state, credentials or Git history bundles.

Use a private user account, restricted local storage and encrypted offline backups. Keep credentials in a password manager or secure runtime injection. Never paste values into commands, commits, logs or support reports. Operate loopback services only on a trusted machine. The offline guard is defense in depth.

The repository has been public. A site allowlist limits Pages content only. Earlier commits can still disclose removed files, including historical bundles and review material. Git ignores prevent ordinary staging of untracked files but can be bypassed by force-add. Review staged paths before committing. Sync providers have their own visibility settings.

For suspected exposure, stop affected processes and sharing, preserve private evidence, revoke or rotate affected credentials with the provider and notify the maintainer privately. Report the affected version and sanitized reproduction steps. Avoid public issues for sensitive findings. Consult [storage rules](documentation/data/DATA_MANAGEMENT.md) and [recovery](documentation/operations/BACKUP_AND_RECOVERY.md).
