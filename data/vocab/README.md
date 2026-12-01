# Vocabulary packs

Each `*.txt` file here is a vocabulary pack for one specialty. Users pick packs in
**Iestatījumi → Vārdnīcas**; their personal list (`medical_terms_lv.txt` in the user folder)
is always added on top.

File format (UTF-8):

```
# comment
*most important term      <- starred terms go into the speech model's prompt first
other term or phrase
```

Rules for contributors:

- One term or phrase per line, written exactly as it should appear in a report (correct diacritics).
- Star only the 20 to 40 terms that the model gets wrong most often; the prompt has room for roughly 600 characters.
- Name the file `<specialty>_lv.txt` and add a header comment with the specialty in Latvian and English.

Packs: `radiology_lv.txt` (radioloģija).

## Pack corrections

A pack can come with a correction table next to it: `<pack>.corrections.txt` (for example
`radiology_lv.corrections.txt`). Each line is `wrong => right`, matched on whole words in any case. A `*` at the
end of both sides keeps the word ending, so one line fixes every inflected form:

```
sveno* => sfeno*            # svenoidālie -> sfenoidālie, svenoetmoidālais -> sfenoetmoidālais
starp skriemeļu => starpskriemeļu
```

The user's own table (*Rīki → Medicīniskā vārdnīca → Labojumi*) runs first. Add pack corrections only for
mistakes seen in real dictation, and add a test case in `tests/test_textproc.py`.
