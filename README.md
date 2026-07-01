# Monitoraggio Mail Pro - Streamlit

Web app Streamlit pronta per GitHub per monitorare Gmail, scaricare allegati, riconoscere automaticamente cliente/pratica e organizzare i documenti in cartelle.

## Funzioni principali

- Monitoraggio mittenti specifici.
- Scarico multiplo email e allegati.
- Abbinamento automatico documenti a cliente/pratica.
- Creazione automatica cliente in anagrafica.
- Cartella temporanea per allegati non riconosciuti.
- Registro CSV completo.
- Blocco duplicati con hash SHA256.
- Possibilità di archiviare o eliminare email già salvate.
- Configurazione persistente: la compili una volta e poi non devi reinserirla.

## Struttura del progetto

```text
Monitoraggio_Mail_Streamlit_GitHub/
├── app.py
├── monitoraggio_mail_pro_v2.py
├── requirements.txt
├── README.md
├── .gitignore
└── .streamlit/
    └── config.toml
```

## Avvio locale

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Configurazione Gmail

Usa una **Password per app Google**, non la password normale.

1. Vai su Google Account > Sicurezza.
2. Attiva verifica in due passaggi.
3. Crea una password per app.
4. Inserisci email e password app nella scheda Configurazione della web app.

## Uso consigliato

1. Avvia la web app.
2. Compila la configurazione iniziale.
3. Salva.
4. Esegui prima in modalità simulazione.
5. Se tutto è corretto, esegui lo scarico reale.
6. Solo dopo verifica, usa archiviazione/eliminazione email salvate.

## Nota sicurezza GitHub

Non caricare mai su GitHub:

- `monitoraggio_mail_pro_config.json`
- password o credenziali
- registri interni
- allegati clienti

Sono già esclusi nel `.gitignore`.
