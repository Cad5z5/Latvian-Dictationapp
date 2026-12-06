# Signing and the Microsoft Store

Windows 11 **Smart App Control** (SAC) blocks every unsigned `.exe` and `.dll` and offers no "Run anyway".
**Microsoft Defender SmartScreen** warns about new programs. Both care about a *digital signature*. This page
lists the ways to get one, what the build already supports, and the exact steps for each.

| Route | Cost | Works with SAC on | Who can use it | Status |
|---|---|---|---|---|
| **A. Microsoft Store (MSIX)** | Free for individuals | Yes; Microsoft signs the package | Anyone with a Microsoft account | Build ready (`-Msix`); needs a Partner Center account |
| B. SignPath Foundation | Free for open source | Yes | Public repo with an OSI license, built in GitHub Actions | Needs the repo to be public |
| C. Own certificate (OV, cloud HSM) | about €150–300 / year | Yes | Identity check of the person or company | Hook ready (`SIGNTOOL_ARGS`) |
| Azure Artifact Signing | about $10 / month | Yes | Companies; individuals only in the USA and Canada | Not available to us now |
| Unsigned (today's test builds) | Free | **No** | Only PCs with SAC Off or Evaluation | Current |

Recommended: **A** for the people who install the app, and later **B** or **C** for the direct-download
`setup.exe` on GitHub.

Rules that do not change:

- No certificate, private key, password or token is ever committed to the repository or written in chat.
  They live only in GitHub encrypted secrets or in the signing service.
- Release certificates are created and exported by a person, never by an automated agent
  (Microsoft's guidance for MSIX signing).

## What the build does

`packaging/build_windows.ps1`:

- `-BuildBootloader` compiles PyInstaller's launcher from source. Prebuilt launchers are shared by many
  malicious programs, so antivirus engines tend to flag them; a self-built one avoids most false alarms.
- `-Msix` makes `dist\Latvian-Dictationapp-<ver>.msix` (program, whisper.cpp, model, VC++ runtime) for the Store.
  The package identity comes from `MSIX_IDENTITY_NAME`, `MSIX_PUBLISHER`, `MSIX_PUBLISHER_DISPLAY`.
- When `SIGNTOOL_ARGS` is set, `packaging/sign.ps1` signs every unsigned `.exe`, `.dll` and `.pyd`, and
  Inno Setup signs `setup.exe` and its uninstaller. Example value for a cloud certificate:
  `/fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /sha1 <thumbprint>`.

The GitHub workflow **Windows installer** passes the secret `SIGNTOOL_ARGS` and the repository variables
`MSIX_*` through when they exist.

## Route A: Microsoft Store, step by step (for the maintainer)

You do this once. It takes about 30 minutes plus Microsoft's review (usually 1–3 working days).

### A1. Create the free developer account

1. Open **https://storedeveloper.microsoft.com** in the browser.
2. Click **Get started** (or **Sign up**). Choose **Individual developer**.
3. Sign in with your Microsoft account (the one you use for Windows, or create one).
4. Fill in your name, country (**Latvia**) and contact details. Confirm the identity check it asks for
   (a photo of an ID card and a selfie, done in the browser or on the phone).
5. When it says the account is ready, you land in **Partner Center**.

### A2. Reserve the app name

1. In Partner Center, click **Apps and games**, then **+ New product**, then **MSIX or PWA app**.
2. Type the name **Latvian-Dictationapp** and click **Check availability**, then **Reserve product name**.

### A3. Copy three values for Claude

1. In the new product, click **Product management** on the left, then **Product identity**.
2. You see three lines. Select each value with the mouse, copy it (**Ctrl+C**) and paste it in the chat with
   Claude (**Ctrl+V**):
   - **Package/Identity/Name** (looks like `12345JoSurname.Latvian-Dictationapp`)
   - **Package/Identity/Publisher** (looks like `CN=1A2B3C4D-....`)
   - **Package/Properties/PublisherDisplayName** (your name)

These are not secret. Claude stores them as repository *variables* and builds a Store package with them.

### A4. Privacy policy

The Store requires a privacy policy link because the app uses the microphone. The text is in
[PRIVACY.md](PRIVACY.md). Because the repository is private, it needs a public copy:

1. Open **https://gist.github.com** (signed in to GitHub).
2. In **Filename including extension…** type `privacy.md`.
3. Paste the text of `PRIVACY.md` into the big box.
4. Click the arrow next to the green button, choose **Create public gist**, then click it.
5. Copy the address from the browser's address bar and send it to Claude.

### A5. Submit (Claude prepares, you click)

Claude builds the `.msix` with your values and gives you a link to download it, plus the texts for the Store
listing. Then, in Partner Center, in the product:

1. Click **Start your submission**.
2. **Pricing and availability**: *Free*. Under **Visibility** choose
   **Hidden in the Store / Private audience** at first, so only people with the link can install it.
3. **Properties**: category **Productivity**; privacy policy link from A4.
4. **Age ratings**: answer the questionnaire (no violence etc.); takes 2 minutes.
5. **Packages**: drag the `.msix` file into the box.
6. **Store listings**: **Add/remove languages** → Latvian and English; paste the texts Claude gives you;
   add at least one screenshot (Claude provides one).
7. **Submission options → restricted capabilities**: the package uses `runFullTrust` (it is a normal desktop
   program). Paste the explanation Claude gives you.
8. Click **Submit to the Store**.

When Microsoft approves it, the product page shows a Store link. Anyone with Windows 11 can install from it,
with Smart App Control on, and gets updates automatically.

## Route B: SignPath Foundation

Free code signing for open-source projects. Conditions: the repository is public, has an OSI license
(Apache-2.0 qualifies), and releases are built from source in GitHub Actions (already the case). Each release is
approved by a maintainer in SignPath's web interface. Apply at **https://signpath.org**. After approval,
SignPath gives a GitHub Action step; it replaces `SIGNTOOL_ARGS`.

## Route C: Own certificate

Buy an OV code-signing certificate stored in a cloud HSM (for example from Certum, SSL.com or Sectigo). Since
2023 certificates come only on hardware or cloud keys, so it cannot be a file in the repository. The vendor's
signing tool is configured as GitHub secrets, and `SIGNTOOL_ARGS` is set to the matching `signtool` options.
