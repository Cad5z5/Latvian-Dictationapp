# Lietotāja ceļvedis

Latvian-Dictationapp pārvērš latviešu runu tekstā tieši jūsu datorā. Internets nav vajadzīgs, un ne audio,
ne teksts netiek nekur sūtīts.

## Pirmā palaišana

1. Palaidiet **Latvian-Dictationapp** no izvēlnes Start (vai Ubuntu lietotņu saraksta).
2. Apakšējā joslā redzams statuss. Pēc dažām sekundēm parādās **„Gatavs · GPU (…)”**.
   Ja redzams **„CPU”**, programma strādā arī bez videokartes, tikai lēnāk.
3. Ja tiek piedāvāts **„Atjaunot diktātu?”**, programma iepriekš tika aizvērta negaidīti (piem., strāvas zudums).
   Izvēlieties **Jā**, lai atgūtu tekstu.

## Diktēšana programmas logā

1. Nospiediet **● Ierakstīt** (vai **F9**) un runājiet dabiskā tempā.
2. Teksts parādās pēc katras īsas pauzes (apmēram 0,7 s).
3. Nospiediet **■ Apturēt**. Tekstu var labot logā tāpat kā jebkurā redaktorā.
4. **Kopēt** (Ctrl+Shift+C) ieliek tekstu starpliktuvē. **Ievietot** (Ctrl+Enter) to ielīmē programmā,
   kas bija aktīva pirms šī loga (piem., slimnīcas informācijas sistēmā).
5. **Jauns diktāts** saglabā pašreizējo tekstu vēsturē (*Fails → Iepriekšējie diktāti*) un notīra logu.

## Diktēšana jebkurā programmā (Ctrl+Alt+Space)

1. Novietojiet kursoru vietā, kur jāparādās tekstam (piem., atzinuma laukā).
2. Nospiediet **Ctrl+Alt+Space** un diktējiet. Programma ieraksta fonā.
3. Vēlreiz nospiediet **Ctrl+Alt+Space**. Teksts tiek ielīmēts kursora vietā.

Latviešu tastatūras izkārtojumā Ctrl+Alt darbojas kā AltGr. Ja īsinājumtaustiņš traucē rakstīt garumzīmes,
nomainiet to sadaļā *Rīki → Iestatījumi* (piem., uz `<f9>`).

Ubuntu ar Wayland: īsinājumtaustiņš tiek iestatīts GNOME iestatījumos instalēšanas laikā. Ja automātiskā
ielīmēšana nav pieejama, teksts paliek starpliktuvē, un to ielīmē ar Ctrl+V.

## Balss komandas

| Sakiet | Rezultāts |
|---|---|
| punkts | . |
| komats | , |
| jautājuma zīme / izsaukuma zīme | ? / ! |
| kols / semikols | : / ; |
| domuzīme / defise / slīpsvītra | – / - / / |
| atvērt iekavas / aizvērt iekavas | ( / ) |
| atvērt pēdiņas / aizvērt pēdiņas | " |
| jauna rindiņa | jauna rinda |
| jauna rindkopa | tukša rinda starp rindkopām |
| dzēst pēdējo vārdu | izdzēš pēdējo vārdu |
| dzēst pēdējo teikumu | izdzēš pēdējo teikumu |
| atsaukt | atceļ pēdējo atpazīto fragmentu |

Pēc punkta, jautājuma vai izsaukuma zīmes un jaunas rindas nākamais vārds sākas ar lielo burtu.
Pēc noklusējuma pieturzīmes liek tikai jūsu komandas. To var mainīt *Iestatījumos*.

Piemērs. Sakiet: *„plaušu lauki bez svaigām infiltratīvām izmaiņām punkts sirds ēna normas robežās punkts”*.
Rezultāts: „Plaušu lauki bez svaigām infiltratīvām izmaiņām. Sirds ēna normas robežās.”

## Skaitļi un mērvienības

Skaitļus ar mērvienībām programma raksta ciparos:

| Sakiet | Rezultāts |
|---|---|
| trīs komats pieci centimetri | 3,5 cm |
| trīs reiz divi milimetri | 3 x 2 mm |
| divi līdz trīs centimetri | 2–3 cm |
| divdesmit pieci procenti | 25 % |
| L četri L pieci | L4-L5 |
| Th divpadsmit | Th12 |

Skaitlis starp diviem skaitļiem pateiktais „komats” ir decimālkomats. Mazi skaitļi bez mērvienības paliek vārdos
(„divi mezgli”). To var izslēgt *Iestatījumos*.

## Veidnes

Sakiet, piemēram, **„veidne krūškurvis norma”**, un tiek ievietots viss normas atradnes teksts.
Veidnes var rediģēt un pievienot: *Rīki → Medicīniskā vārdnīca → Veidnes*. Katra veidne sākas ar rindu
`## frāze`, zem tās ir ievietojamais teksts.

## Runāt, turot taustiņu (vai kājas pedāli)

*Iestatījumos* laukā „Runāt, turot taustiņu” ierakstiet, piem., `<f8>`. Turiet F8 nospiestu un runājiet;
atlaižot teksts tiek ievietots aktīvajā programmā. USB kājas pedāļi parasti darbojas kā šāds taustiņš.

## Medicīniskā vārdnīca

*Rīki → Medicīniskā vārdnīca*:

- **Termini:** jūsu personīgie termini, viens rindā. Ar `*` atzīmējiet svarīgākos (tos modelis „dzird” vispirms).
  Termini palīdz arī atjaunot garumzīmes un mīkstinājumus (piem., „skembains” → „šķembains”).
- **Labojumi:** ja programma regulāri kļūdās vienā vārdā, pievienojiet rindu `nepareizi => pareizi`.
- **Balss komandas:** saraksts un faila atrašanās vieta.

*Rīki → Iestatījumi → Vārdnīcas* ieslēdz specialitāšu vārdnīcas (pēc noklusējuma: radioloģija).

## Iestatījumi

| Iestatījums | Ieteikums |
|---|---|
| Runas modelis | **Precīzs (q8_0)**. „Mazāk atmiņas (q5_0)” tikai tad, ja videokartē ir mazāk par 4 GB atmiņas. |
| Izmantot videokarti | Ieslēgts. Ja GPU nav pieejams, programma pati pārslēdzas uz CPU. |
| Mikrofons | Izvēlieties galvas mikrofonu vai diktēšanas mikrofonu, ja tāds ir. |
| Pauze teksta izvadei | 700 ms. Palieliniet, ja teikumi tiek sadalīti pārāk bieži. |

## Padomi labākai precizitātei

- Runājiet skaidri, tuvu mikrofonam, klusā telpā.
- Starp teikumiem ieturiet īsu pauzi; teksts parādīsies ātrāk.
- Retus terminus pievienojiet vārdnīcai ar `*`.
- Atkārtotas kļūdas labojiet ar tabulu *Labojumi*.

## Problēmu novēršana

| Problēma | Risinājums |
|---|---|
| Statusā „CPU”, lai gan ir NVIDIA karte | Atjauniniet NVIDIA draiveri un restartējiet programmu. |
| Nekas netiek atpazīts | Pārbaudiet mikrofonu *Iestatījumos*; skaļuma josla zem pogām kustas, kad runājat. |
| Ctrl+Alt+Space nedarbojas | Iespējams, cita programma to izmanto. Nomainiet īsinājumtaustiņu *Iestatījumos*. |
| Teksts netiek ielīmēts | Teksts vienmēr ir starpliktuvē: ielīmējiet ar Ctrl+V. |
| Ātruma un atmiņas pārbaude | *Palīdzība → Sistēmas pārbaude*. Rezultātu nokopējiet ar „Kopēt rezultātu”. |

Žurnālfaili: `%APPDATA%\Latvian-Dictationapp\logs` (Windows) vai `~/.local/share/Latvian-Dictationapp/logs` (Ubuntu).

## Privātums

- Programma nesazinās ar internetu.
- Audio fragmenti tiek īslaicīgi saglabāti diskā tikai līdz to atpazīšanai (avārijas gadījumam) un pēc tam izdzēsti.
- Pēdējo 50 diktātu teksti glabājas jūsu lietotāja mapē (*Fails → Iepriekšējie diktāti*).
