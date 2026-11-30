# Freeze grafica tablet 1.0.6 — 30 novembre 2026
Nessun nuovo sviluppo grafico o operativo; correggere esclusivamente eventuali difetti riprodotti sul dispositivo.
Build Android riuscita: https://github.com/Jorrob98/PROVA2026/actions/runs/46417971561
Commit sorgente ac22cc7b20a881b206833fae4061c5884412b917.
APK firmato SHA-256: 3df6b89f78306731fbc90f507e425ce16757f9bb324036003645100b5735f7d6
Certificato identico alla 1.0.5. Package it.jorrob.patentetab, versionCode 7, versionName 1.0.6.
Pubblicazione verificata: https://github.com/Jorrob98/PROVA2026/actions/runs/46418513216
Diff sorgenti rispetto 1.0.5: tablet-capture.css, versione in app/build.gradle e fallback versione in TabletUpdates.java. Nessun altro file cambiato. Nessuna modifica Windows.
Test grafico statico Chromium: sei stati (cliente, camera, editor, confronto, firma, fine), sei viewport (600x850, 720x1050, 800x1100, 960x600, 1100x720, 800x480), due DOM/CSS web (candidato e riferimento 0.8.8): 72 casi, nessuna eccedenza oltre 2 pixel nel campione. Area firma 800x480 da 758x136 a 758x166 pixel CSS, cursori da 16 a 24 pixel. Test con script applicativi esclusi e stati impostati per simulazione, non test end-to-end.
Restano da verificare su tablet reale: home nativa, fotocamera e editor live, firma con dito, tastiera, avvisi lunghi, aggiornamento in-place e salvataggio PC. Non certificare collaudo fisico senza risultati. Mantieni accessibile ogni controllo anche se su schermi ancora più piccoli o con tastiera aperta fosse necessario scorrere.
APK e sorgenti archiviati nella Libreria Patente Studio.