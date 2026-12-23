# Translating Task Meter

Task Meter uses GNU gettext. US English is the source language. The Brazilian Portuguese catalog in `po/pt_BR.po` is a working example. You only need a PO editor such as Poedit and GNU gettext to add another language. No Python edits or administrator access are required to load a new catalog.

## Add a translation

1. From this directory run `msginit --no-translator --locale=es_ES.UTF-8 --input=po/taskmtr.pot --output-file=po/es_ES.po`. Replace es_ES with your locale. Alternatively, open the POT file in Poedit, select the language, and save it under po/ using an ISO language code with an optional territory, such as fr or fr_CA.
2. Set the Language field to your locale and add the optional X-Language-Name header in the language itself. Use UTF-8. Example header lines inside the initial empty entry follow.

```po
"Language: es_ES\n"
"X-Language-Name: Español (España)\n"
```

3. Translate each msgstr. Keep placeholders such as {count}, {language}, {page}, {pid} and {name} unchanged. Leave untranslated entries blank for English fallback.
4. Run `sh translations.sh build`. This checks the translations and writes locale/es_ES/LC_MESSAGES/taskmtr.mo. Relaunch Task Meter and select Settings → Language → Apply and restart. The menu discovers compiled catalogs automatically.
5. Check the small window layout, unit labels, search, error messages and confirmation buttons. Submit the PO file and include the compiled MO for packages distributed directly from this tree. Run `sh install.sh` again to update a local installation.

## Update an existing translation

Developers should wrap new user-facing strings with tr() and use named format fields. Run `sh translations.sh template`, then `msgmerge --update --backup=none po/es_ES.po po/taskmtr.pot`. Review fuzzy entries before building. The template is generated using xgettext. Do not edit it by hand.

## Adicionar um idioma

Abra po/taskmtr.pot no Poedit, crie uma tradução e salve em po/CODIGO.po. Use o código do idioma, por exemplo es_ES. Inclua X-Language-Name no cabeçalho para exibir o nome nativo no seletor. Preserve os campos entre chaves. Execute `sh translations.sh build` com o pacote gettext instalado e reabra o programa. O catálogo aparecerá em Configurações → Idioma. O arquivo pt_BR.po serve como exemplo.

## Locale behavior

The default is auto. LANGUAGE supplies preferred message locales, with LC_ALL, LC_MESSAGES and LANG determining the base locale. C and POSIX use English. The resolver tries exact and generic matches and a unique same-language variant. Missing translations use US English. Selecting another language writes only the Task Meter language preference under XDG_CONFIG_HOME. Service descriptions, application names, driver messages and GTK-provided menus can retain their own locale.

