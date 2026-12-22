# Code signing policy

**RC5.1.2 is unsigned.** The [Windows installer](https://github.com/aliahmadilegal-oss/PersianDeID/releases/tag/v0.11.0-rc.5.1.2) predates the proposed signing process. There is no signing certificate or endorsement for this build. A checksum can detect a mismatch with the published file. It cannot establish the publisher's identity.

**نسخهٔ RC5.1.2 امضای دیجیتال ندارد.** پیش از نصب [هش فایل](DESKTOP.md#sha-256) را بررسی کنید. اگر نتیجه یکسان نیست، نصب را متوقف کنید. محافظت ویندوز را غیرفعال نکنید.

## Check the downloaded file

In PowerShell, from the folder containing the download, run

```powershell
$file = '.\PersianDeID-AI-RC5.1.2-Desktop-x64.exe'
Get-FileHash -LiteralPath $file -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath $file | Select-Object Status, SignerCertificate
```

Compare the hash against the [tagged checksum](https://github.com/aliahmadilegal-oss/PersianDeID/blob/v0.11.0-rc.5.1.2/installer/desktop/SHA256SUMS.txt). For this exact EXE, the expected signature status is `NotSigned`. If a future release says it is signed, check that the status is `Valid` and that the publisher matches the release notes. Report unexpected results through [Security](../SECURITY.md) without sharing private documents.

## Scope of future signing

PersianDeID is seeking eligibility for the SignPath Foundation open-source program. The proposed arrangement, subject to acceptance, is **Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/)**. No current asset uses that service.

[Ali Ahmadi](https://github.com/aliahmadilegal-oss) maintains this project. In the current single-maintainer project the maintainer is the committer, reviewer for outside contributions and release approver. These roles do not represent independent reviews.

Before signing any release, the maintainer must

1. Require multi-factor authentication for all team members on GitHub and the signing service. Review external contributions, build scripts and dependency changes.
2. Build from the reviewed revision using GitHub-hosted runners. Record the commit, build run, tested artifacts and dependency inventory. Check product names and versions on all first-party Windows binaries.
3. Approve each signing request manually. Sign only PersianDeID's own outputs. Do not sign third-party binaries, external models, files supplied by users or locally substituted builds.
4. Verify the signed package on Windows, test it on synthetic inputs, then calculate and publish the final SHA-256 and expected publisher with the new release. Preserve the existing release unchanged.

## Privacy

[Privacy policy](../PRIVACY.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md) · [Limitations](LIMITATIONS.md)

The signing workflow must use only software build outputs. Documents, annotations, private paths and local logs must never enter signing requests. The AI installer can fetch models from [Hugging Face](https://huggingface.co/privacy) or import matching local folders. Windows components, including WebView2, are subject to [Microsoft's privacy statement](https://privacy.microsoft.com/privacystatement). Document analysis runs locally. Human review is essential before sharing an output.
