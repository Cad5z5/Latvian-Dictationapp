# Testing on Windows 11, step by step

This guide is for someone who has never used GitHub or a terminal. It takes about 20 minutes of your time
(plus waiting for downloads). You need the Windows 11 PC with the NVIDIA GeForce GTX 1660 Ti, and you need to
be signed in to GitHub in the web browser on that PC.

## Why Windows blocked the earlier download

Windows 11 has a protection called **Smart App Control**. When it is on, Windows refuses to run any program
that is not *digitally signed* by a known publisher, and there is no "Run anyway" button. Our test builds are
not signed yet (signing needs a certificate or the Microsoft Store, see [SIGNING_AND_STORE.md](SIGNING_AND_STORE.md)).
The earlier download also came as a 2 GB zip that you had to unpack with 7-Zip, and 7-Zip itself was blocked
for the same reason.

What changed:

- There is **no zip any more**. You download two plain files: the installer and the speech model.
- If you need to unpack anything, use Windows' own **Extract All**, never 7-Zip.
- Once the app is in the Microsoft Store (signed by Microsoft), Smart App Control lets it run with no changes
  at all. That is the long-term way (Part 0).

## Part 0. If the app is already in the Microsoft Store

If Claude sent you a Microsoft Store link: open the link, click **Get** (or **Install**), wait, then click
**Open**. Skip to Part 4. Nothing else in this guide is needed.

## Part 1. Check whether Smart App Control is on

1. Click the **Start** button, type **Smart App Control** (Latvian Windows: **Viedā lietotņu kontrole**) and
   press **Enter**. The *Windows Security* window opens.
2. Look at which circle is selected: **On**, **Evaluation**, or **Off**
   (Latvian: **Ieslēgts**, **Novērtēšana**, **Izslēgts**).
   - **Off** or **Evaluation**: continue with Part 2.
   - **On**: the unsigned test build will be blocked. Do **not** turn security off because of this guide.
     Tell Claude "Smart App Control is On" and wait for the Store or signed version. Close the window.

## Part 2. Download the two files

1. Open the web browser (Edge or Chrome).
2. Go to **https://github.com/Cad5z5/Latvian-Dictationapp/releases/tag/test-build**
   If GitHub asks you to sign in, sign in with your GitHub account.
3. At the bottom of the page, under **Assets**, click these two files one after the other:
   - `Latvian-Dictationapp-0.1.1-setup.exe` (about 0.8 GB)
   - `ggml-model-q8_0.bin` (about 1.7 GB)
4. Wait until both downloads have finished (the browser shows them in the top right corner).
   - If Edge says *"…isn't commonly downloaded"*, click the **…** next to it, then **Keep**,
     then **Show more**, then **Keep anyway**.
5. Both files are now in your **Downloads** folder. Keep them together there.

## Part 3. Install

1. Press **Windows key + E** to open File Explorer, and click **Downloads** on the left.
2. **Double-click** `Latvian-Dictationapp-0.1.1-setup.exe`.
3. Windows may show a blue window **"Windows protected your PC"**. This appears because the program is new.
   Click **More info**, then click **Run anyway**.
4. Windows asks "Do you want to allow this app to make changes?". Click **Yes**.
5. In the installer:
   1. **License**: choose *I accept the agreement*, click **Next**.
   2. **Destination**: leave as it is, click **Next**.
   3. **Components**: leave **Standard**, click **Next**.
   4. **Start Menu folder**: click **Next**.
   5. **Additional tasks**: tick *Create a desktop shortcut* if you want one, click **Next**.
   6. Click **Install**. The installer copies the speech model from your Downloads folder automatically.
   7. Leave **Launch Latvian-Dictationapp** ticked and click **Finish**.

If you forgot the model file, the installer tells you so. That is fine: when the app starts it asks for the
model file. Click **OK**, go to **Downloads**, click `ggml-model-q8_0.bin`, click **Open**, and wait about a
minute while it is copied.

## Part 4. Run the system check

1. The program window opens. Look at the **bottom left** of the window. Wait until it says
   **Gatavs · GPU (NVIDIA GeForce GTX 1660 Ti) · ggml-model-q8_0.bin**. This can take up to a minute the first time.
   - If it says **CPU** instead of GPU, still continue. The check will tell us why.
2. In the menu at the top, click **Palīdzība** (Help), then **Sistēmas pārbaude (ātrums un atmiņa)…**
3. A window opens with a short Latvian text in italics. Get ready to read it aloud.
4. Click **Pārbaudīt ar manu balsi (20 s)** and immediately read the text aloud, clearly, at normal speed.
   The window counts down 20 seconds.
5. Wait about one minute. Do not close the window. The check is finished when the text area fills with lines
   starting with `app`, `gpu`, `device`, `VRAM`, `RAM` and ends with `RESULT`.
6. Click **Kopēt rezultātu** (Copy result).
7. Go back to the chat with Claude, click in the message box, press **Ctrl+V**, and send it.

That is all. Claude reads the numbers (speed, GPU memory, RAM, and how well your sentence was recognized)
and writes them into the documentation.

## If something goes wrong

| What you see | What to do |
|---|---|
| "An Application Control policy has blocked this file" | Smart App Control is On (Part 1). Tell Claude; wait for the Store or signed version. |
| Windows Defender says it found a virus in the setup file | Very likely a false alarm on a new, unsigned program. Do not run it. Take a screenshot (**Windows key + Shift + S**) and send it to Claude, who reports it to Microsoft and rebuilds. |
| The release page shows **404** | You are not signed in to GitHub, or no test build exists yet. Sign in, or ask Claude. |
| "Windows protected your PC" has no **Run anyway** button | Click **More info** first; the button appears below. |
| The app asks for the model file | Part 3, last paragraph. |
| Bottom of the window shows red text | Take a screenshot (**Windows key + Shift + S**, drag over the window) and paste it in the chat with **Ctrl+V**. |
| Nothing happens when you speak | Check that a microphone is plugged in. Then **Rīki → Iestatījumi → Mikrofons**, choose your microphone, **Save**, and repeat Part 4. |

The result is also saved as a file in `%APPDATA%\Latvian-Dictationapp\logs\` (paste that path into the
File Explorer address bar to open the folder).
