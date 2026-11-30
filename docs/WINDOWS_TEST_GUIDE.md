# Testing on Windows 11, step by step

This guide is for someone who has never used GitHub or a terminal. It takes about 20 minutes of your time
(plus waiting for downloads). You need the Windows 11 PC with the NVIDIA GeForce GTX 1660 Ti, and you need to
be signed in to GitHub in the web browser on that PC.

## Part 1. Download the installer

1. On the Windows PC, open the web browser (Edge or Chrome).
2. Go to **https://github.com/Cad5z5/Latvian-Dictationapp/actions/workflows/windows-installer.yml**
   If GitHub asks you to sign in, sign in with your GitHub account.
3. You see a list of runs. Click the **top run that has a green ✓ tick** in front of it.
   (A yellow dot means it is still building. Wait and refresh the page with F5.)
4. On the run page, scroll down to the section **Artifacts**.
5. Click **Latvian-Dictationapp-windows-installer**. A zip file of about 2 GB starts downloading.
   Wait until the download finishes (the browser shows it in the top right corner).

## Part 2. Unpack it

1. Press **Windows key + E** to open File Explorer, and click **Downloads** on the left.
2. Find **Latvian-Dictationapp-windows-installer.zip**. **Right-click** it and choose **Extract All…**,
   then click **Extract**.
3. A new folder opens. It contains two files:
   - `Latvian-Dictationapp-0.1.0-setup.exe`
   - `Latvian-Dictationapp-0.1.0-setup-1.bin`

   Keep both files in this folder. The installer needs both.

## Part 3. Install

1. **Double-click** `Latvian-Dictationapp-0.1.0-setup.exe`.
2. Windows may show a blue window **"Windows protected your PC"**. This appears because the program is new and
   not yet signed. Click **More info**, then click **Run anyway**.
3. Windows asks "Do you want to allow this app to make changes?". Click **Yes**.
4. In the installer:
   1. **License**: choose *I accept the agreement*, click **Next**.
   2. **Destination**: leave as it is, click **Next**.
   3. **Components**: leave **Standard**, click **Next**.
   4. **Start Menu folder**: click **Next**.
   5. **Additional tasks**: tick *Create a desktop shortcut* if you want one, click **Next**.
   6. Click **Install**. This takes a few minutes (it copies about 3 GB).
   7. Leave **Launch Latvian-Dictationapp** ticked and click **Finish**.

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
| No **Artifacts** section on the run page | The build is still running or failed. Send Claude the link of the page. |
| The download stops or fails | Click the artifact name again to restart the download. |
| "Windows protected your PC" has no **Run anyway** button | Click **More info** first; the button appears below. |
| Installer says a `.bin` file is missing | The `.exe` and `.bin` files must be in the same folder. Extract the zip again. |
| Bottom of the window shows red text | Take a screenshot (**Windows key + Shift + S**, drag over the window) and paste it in the chat with **Ctrl+V**. |
| Nothing happens when you speak | Check that a microphone is plugged in. Then **Rīki → Iestatījumi → Mikrofons**, choose your microphone, **Save**, and repeat Part 4. |

The result is also saved as a file in `%APPDATA%\Latvian-Dictationapp\logs\` (paste that path into the
File Explorer address bar to open the folder).
