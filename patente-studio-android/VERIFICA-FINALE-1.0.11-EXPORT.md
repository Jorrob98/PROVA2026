# Tablet 1.0.11 — verifica complementare, 30 novembre 2026
Artefatto unsigned della build 46462535204 verificato: SHA-256 9b46ac056655bd82522ac668559aaefe1b008c50309fced110ccc1008f821b25.
Rieseguiti harness Java (22/22) e JS (16/16) sui sorgenti identici a quelli estratti dal kit. Stub per Android, archivio, bridge e rete: nessuna prova fisica Keystore.
## Nuova prova effettiva di esportazione
In copia temporanea dei sorgenti PC 0.9.2, senza modificarne il codice operativo, test Go TestTabletReceiptLocal mediante httptest e App.ServeHTTP, POST /api/jobs con autorizzazione capture fittizia, archivio e cartella temporanei. Due fotografie campione pubbliche (skimage astronaut e matplotlib grace_hopper) ritagliate/ridimensionate a 260x315, firma sintetica. Nessun dato di cliente.
- FOTO CLIENTE PROVA1.jpg: JPEG decodificato 260x315, 24396 byte, SHA256 c55e06c08523dd982a8415257aa660191c48a3f4e4b9c55bc41a78c4afa0ac67
- FOTO CLIENTE PROVA2.jpg: JPEG decodificato 260x315, 28427 byte, SHA256 9098319e2c7781651631674802eb3c0760fdab867da23fb2b7f2d8d620bd3d8a
- FIRMA CLIENTE PROVA1.jpg e PROVA2.jpg: JPEG decodificati 236x47, 3422 byte ciascuno, SHA256 3707f7db53d616f7e9cdcba0c058fc1d3593f5e7b2316c6bce1c9e7171d68a3b
- 2 retry identici: stesso ID e riferimenti file. 2 conflitti ID con cognome diverso: HTTP 400. Esattamente 4 file finali. 9 verifiche riportate PASS.
- Gli hash sono calcolati sui file effettivamente scritti dal test, non restituiti dalla ricevuta legacy; non equivalgono a verifica crittografica automatica lato tablet. La ricodifica JPEG lato PC può modificare i byte.
## Blocchi alla pubblicazione
- Nessun tablet fisico o PC dell'agenzia accessibile da remoto. Nessuna prova fisica di spegnimento o persistenza Keystore.
- La prova JPEG non esegue inferenza MediaPipe: WebGL assente nel browser di test. Non dichiarare verificata rimozione sfondo reale.
- Ultimo contratto individuato PC 0.9.5 v4: sperimentale, test_only, non definitivo; CA agenzia e discovery autenticato mancanti. Nessuna API esterna necessaria; comunicazione interna LAN.
- Feed pubblico 1.0.9 invariato. Candidata 1.0.11 non firmata e non pubblicata.
## Accettazione fisica da eseguire dopo disponibilità del contratto definitivo
Usare tablet e archivio di test separati, dati fittizi; acquisire foto e firma, scollegare il PC, confermare invio, verificare coda, chiudere/riavviare tablet, verificare recupero, riattivare gateway autorizzato (anche con nuovo IP), verificare una sola coppia di file e ricevuta coerente, controllare JPEG e hash tramite il protocollo definitivo, ripetere con omonimi e ricevuta errata. Misurare tempi AI a freddo e caldo e verificare bordi capelli/vestiti/ombre su foto autorizzate. Solo dopo esiti positivi firmare e pubblicare sul feed operativo. Non modificare Windows in questa chat.