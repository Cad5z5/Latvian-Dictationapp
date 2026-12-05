# Latvian-Dictationapp: uzstādīšana Windows 11 datorā

Īss ceļvedis ārstam, kurš programmu uzstāda pirmo reizi. Aizņem apmēram 20 minūtes.

> **Svarīgi, pirms sākat**
> - Šī ir **testa versija**. Windows versija ir pārbaudīta tikai automātiski uz Windows mākoņa datora, vēl ne
>   uz īsta ārsta datora. Programma var kļūdīties.
> - **Pirms ievietojat tekstu atzinumā, izlasiet un pārbaudiet katru diktēto teikumu**, īpaši skaitļus,
>   mērvienības, pusi (labā/kreisā) un līmeņus (L4-L5).
> - Programma strādā **bez interneta**. Balss un teksts nekur netiek sūtīti; viss paliek šajā datorā.

## Kas vajadzīgs

- Windows 11, 64 bitu, vismaz 8 GB RAM un 4 GB brīvas vietas diskā.
- Mikrofons (austiņas ar mikrofonu dod labāko rezultātu).
- Ieteicama **NVIDIA** videokarte (piem., GTX 1660 vai jaunāka). Bez tās programma strādā uz procesora:
  teksts parādās tikai pēc katras frāzes, un vecākā datorā tas var būt lēnāk par runu.
- Divi faili, ko jums iedos programmas nodevējs (zibatmiņā vai saitē):
  - `Latvian-Dictationapp-0.1.0-setup.exe` (programma, ~0,4 GB)
  - `ggml-model-q8_0.bin` (runas modelis, ~1,7 GB)

## 1. solis. Pārbaudiet "Viedo lietotņu kontroli" (Smart App Control)

Windows 11 aizsardzība **Viedā lietotņu kontrole** neļauj palaist programmas, kurām nav digitāla paraksta.
Šai testa versijai paraksta vēl nav.

1. Noklikšķiniet **Sākt** (Windows poga), ierakstiet **Viedā lietotņu kontrole**
   (angliski: **Smart App Control**) un nospiediet **Enter**. Atveras logs *Windows drošība*.
2. Apskatiet, kurš aplītis ir atzīmēts:
   - **Izslēgts** (Off) vai **Novērtēšana** (Evaluation): viss kārtībā, ejiet uz **3. soli**.
   - **Ieslēgts** (On): izlasiet 2. soli.

## 2. solis. Tikai, ja Viedā lietotņu kontrole ir "Ieslēgta"

Kamēr tā ir ieslēgta, programma **netiks palaista** (Windows rādīs "Lietojumprogrammu kontroles politika
bloķēja šo failu"). Ir divas iespējas:

**A. Pagaidīt parakstītu versiju.** Drošākais ceļš, bet tas prasīs laiku (dienas vai nedēļas).

**B. Izslēgt Viedo lietotņu kontroli.** Ko tas nozīmē:
- **Paliek ieslēgts**: Microsoft Defender pretvīrusu aizsardzība un SmartScreen brīdinājumi par lejupielādēm.
- **Zūd**: papildu slānis, kas automātiski bloķē nepazīstamas programmas.
- **Vai to var ieslēgt atpakaļ?** Jaunākajos Windows 11 atjauninājumos (24H2 un 25H2) to var ieslēgt atkal
  bez Windows pārinstalēšanas. Vecākās versijās izslēgšana bija **neatgriezeniska** (atpakaļ tikai,
  pārinstalējot Windows). Pārbaudiet versiju: **Sākt** → ierakstiet **winver** → **Enter**. Ja redzat
  *Versija 24H2* vai *25H2* un sistēma ir atjaunināta (*Iestatījumi → Windows Update → Meklēt atjauninājumus*),
  ieslēgšana atpakaļ parasti ir iespējama. Pilnībā to garantēt nevaram.
- Ja dators pieder slimnīcai vai to pārvalda IT nodaļa, **vispirms jautājiet IT**.

Kā izslēgt (ja izlēmāt par B):
1. Tajā pašā logā (1. solis) atzīmējiet **Izslēgts** (Off).
2. Apstipriniet ar **Jā**. Datoru pārstartēt nav nepieciešams.

## 3. solis. Sagatavojiet failus

1. Iekopējiet **abus** failus **vienā mapē**, piemēram, mapē **Lejupielādes** (Downloads).
   (Atveriet Failu pārlūku ar **Windows taustiņš + E**, kreisajā pusē izvēlieties *Lejupielādes*.)
2. Nekas nav jāatarhivē: tie ir parasti faili, nevis zip.

## 4. solis. Uzstādiet

1. **Divreiz noklikšķiniet** uz `Latvian-Dictationapp-0.1.0-setup.exe`.
2. Ja parādās zils logs **"Windows aizsargāja jūsu datoru"** (*Windows protected your PC*):
   noklikšķiniet **Papildinformācija** (*More info*), tad **Tik un tā palaist** (*Run anyway*).
   Tas parādās, jo programma ir jauna un vēl nav parakstīta.
3. Jautājumam "Vai atļaut šai programmai veikt izmaiņas?" atbildiet **Jā**.
4. Uzstādīšanas vednis ir angļu valodā:
   1. **I accept the agreement** → **Next**
   2. Mape: atstājiet, kā ir → **Next**
   3. **Components**: atstājiet *Standard* → **Next**
   4. **Next** (izvēlne Sākt)
   5. Ja vēlaties ikonu uz darbvirsmas, atzīmējiet *Create a desktop shortcut* → **Next**
   6. **Install**. Runas modelis tiek nokopēts no tās pašas mapes (1–2 minūtes).
   7. Atstājiet atzīmētu *Launch Latvian-Dictationapp* → **Finish**.

## 5. solis. Pirmā palaišana un pārbaude

1. Programmas logā skatieties **apakšā pa kreisi**. Pagaidiet līdz minūtei, līdz redzams
   **Gatavs · GPU (…)** (ar NVIDIA karti) vai **Gatavs · CPU** (bez tās).
2. Ja Windows jautā par **mikrofona** atļauju, atļaujiet.
3. Izvēlnē **Palīdzība** → **Sistēmas pārbaude (ātrums un atmiņa)…**
4. Noklikšķiniet **Pārbaudīt ar manu balsi (20 s)** un skaļi nolasiet slīprakstā redzamo tekstu.
5. Pēc apmēram minūtes noklikšķiniet **Kopēt rezultātu** un nosūtiet to programmas nodevējam (piem., e-pastā ar **Ctrl+V**).
   Tas palīdz pārliecināties, ka viss strādā pareizi šajā datorā.

## 6. solis. Diktēšana

- **● Ierakstīt** (vai **F9**): runājiet dabiskā tempā. Ar NVIDIA karti vārdi parādās runāšanas laikā un
  frāzes beigās tiek precizēti.
- **■ Apturēt** (vai vēlreiz **F9**).
- Pieturzīmes programma liek pati; var arī pateikt **"punkts"**, **"komats"**, **"jauna rindiņa"**.
- **Kopēt** nokopē tekstu, **Ievietot** ielīmē to iepriekš aktīvajā programmā.
- Diktēšana tieši citā programmā: novietojiet kursoru tur, nospiediet **Ctrl+Alt+Space**, runājiet,
  vēlreiz **Ctrl+Alt+Space**: teksts tiek ielīmēts.
- Programmu pilnībā aizver ar **Fails → Iziet** (aizverot logu, tā paliek darboties fonā, ikona pie pulksteņa).
- Pilns ceļvedis: [USER_GUIDE.md](USER_GUIDE.md).

## Ja kaut kas notiek

| Ko redzat | Ko darīt |
|---|---|
| "Lietojumprogrammu kontroles politika bloķēja šo failu" / *An Application Control policy has blocked this file* | Viedā lietotņu kontrole ir ieslēgta. Skatiet 2. soli. |
| Microsoft Defender ziņo par vīrusu iestatīšanas failā | Visticamāk, kļūdaina trauksme jaunai, neparakstītai programmai. **Neizslēdziet Defender.** Nepalaidiet failu, uzņemiet ekrānuzņēmumu (**Windows + Shift + S**) un nosūtiet programmas nodevējam. |
| Zilais logs bez pogas **Tik un tā palaist** | Vispirms noklikšķiniet **Papildinformācija**. |
| Uzstādītājs saka, ka modelis nav atrasts | Programma to pajautās pirmajā palaišanā: **Labi**, izvēlieties `ggml-model-q8_0.bin`, **Atvērt**, pagaidiet minūti. |
| Apakšā sarkans teksts vai "Runas dzinējs nestartēja" | Ekrānuzņēmums un nosūtiet programmas nodevējam. |
| Runājot nekas nenotiek | Pārbaudiet mikrofonu: **Rīki → Iestatījumi → Mikrofons**, izvēlieties savu, **Saglabāt**. |
| Teksts sajaukts, vārdi pārgriezti ("devi*"), daudz "?" | **Palīdzība → Saglabāt diagnostiku**, nosūtiet failu no darbvirsmas programmas nodevējam. Pagaidām: **Rīki → Iestatījumi**, noņemiet ķeksi *Garās frāzēs izvadīt tekstu arī pie īsām pauzēm*, **Saglabāt**. |
| Teksts parādās tikai pirmajiem vārdiem, tad "Apstrādā…" un nekas | Aizveriet citas smagas programmas (DICOM skatītājus), pagaidiet. Pēc tam **Palīdzība → Saglabāt diagnostiku** un nosūtiet failu no darbvirsmas programmas nodevējam. |
| Teksts parādās ļoti lēni | Visticamāk, datoram nav NVIDIA kartes (apakšā "CPU"). Runājiet īsākās frāzēs ar pauzēm. |

---

## Programmas nodevējam: kā sagatavot failus

1. Atveriet **https://github.com/Cad5z5/Latvian-Dictationapp/releases/tag/test-build** (pierakstījies GitHub).
2. Sadaļā **Assets** lejupielādējiet abus failus: `…-setup.exe` un `ggml-model-q8_0.bin`.
3. Iekopējiet abus zibatmiņā (vismaz 4 GB) vai savā Google Drive / OneDrive mapē un nosūtiet ārstam saiti.
   GitHub repozitorijs ir privāts, tāpēc ārsts pats tur failus nevar lejupielādēt.
4. Iedodiet ārstam šo ceļvedi.
