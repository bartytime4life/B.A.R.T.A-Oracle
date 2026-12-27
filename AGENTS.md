# Public repository privacy

- Keep personal information, financial records, account identifiers and credentials outside Git. Use synthetic account fixtures. Never include private data in commits, PR text, issues, screenshots, diagnostic output, CI logs or artifacts.
- Do not collect or inspect an operator's private key or paste it into a command. Run account checks locally only at the operator's request. Report success or a sanitized error, without balances or identifiers.
- Before publishing, review the staged paths and patch for personal data. Check both author and committer metadata. Use the public GitHub handle and its verified GitHub no-reply address for owner commits. Avoid publishing routes that substitute a personal email. Verify the resulting remote commit.
