# -*- coding: utf-8 -*-
"""
Monitoraggio Mail Pro - Streamlit
Dashboard per configurare ed eseguire lo scarico allegati Gmail con abbinamento automatico cliente/pratica.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / "monitoraggio_mail_pro_config.json"
REGISTRO_FILE = APP_DIR / "registro_monitoraggio_mail.csv"
ANAGRAFICA_FILE = APP_DIR / "anagrafica_clienti_mail.csv"
LOG_FILE = APP_DIR / "log_monitoraggio_mail.txt"
SCRIPT_FILE = APP_DIR / "monitoraggio_mail_pro_v2.py"

DEFAULT_SENDERS = [
    "elibetty731@gmail.com",
    "Valentinaboratto82@gmail.com",
    "stefano.faraone@eurofintechsrl.it",
    "praticheBS@proton.me",
    "sergio.pedolazzi@katudi.it",
    "paolo.baldinelli@katudi.it",
    "pratiche@katudi.it",
    "niccolo.sovico@ener2crowd.com",
]

DEFAULT_KEYWORDS = [
    "contratto", "fattura", "pagamento", "delibera", "KYC", "documentazione",
    "firma", "pratica", "finanziamento", "richiesta", "integrazione",
    "bilancio", "visura", "centrale rischi", "business plan", "DSCR",
]


def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            st.warning("Config non leggibile: creo una configurazione pulita.")
    return {
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "email_account": "",
        "app_password": "",
        "mailbox": "INBOX",
        "giorni_da_controllare": 2,
        "solo_non_lette": False,
        "max_email_per_run": 100,
        "cartella_base": "MONITORAGGIO MAIL/Mail scaricate",
        "cartella_da_verificare": "MONITORAGGIO MAIL/Da verificare",
        "cartella_log": "MONITORAGGIO MAIL/Log monitoraggio",
        "cartella_anagrafica": "MONITORAGGIO MAIL/Anagrafica clienti",
        "rinomina_file": "YYYY-MM-DD_Azienda_NomeOriginale",
        "evita_duplicati": True,
        "crea_cliente_automatico": True,
        "archivia_email_salvate": False,
        "elimina_email_salvate": False,
        "marca_lette_email_salvate": True,
        "cartella_mail_archiviate_imap": "[Gmail]/All Mail",
        "mittenti_monitorati": DEFAULT_SENDERS,
        "parole_chiave_priorita": DEFAULT_KEYWORDS,
        "aziende_pratiche": [],
    }


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def run_script(*args: str) -> tuple[int, str]:
    cmd = [sys.executable, str(SCRIPT_FILE), *args]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        cmd,
        cwd=str(APP_DIR),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        timeout=600,
    )
    return result.returncode, result.stdout


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, sep=";")
    except Exception:
        try:
            return pd.read_csv(path)
        except Exception:
            return pd.DataFrame()


st.set_page_config(page_title="Monitoraggio Mail Pro", page_icon="📩", layout="wide")
st.title("📩 Monitoraggio Mail Pro")
st.caption("Gmail → allegati → cliente/pratica → cartelle → registro. Versione Streamlit per GitHub.")

cfg = load_config()

with st.sidebar:
    st.header("Comandi")
    dry_run = st.toggle("Simulazione senza salvare", value=True)
    archive_saved = st.toggle("Archivia email salvate", value=False)
    delete_saved = st.toggle("Elimina email salvate", value=False)
    st.warning("Usa eliminazione solo dopo aver verificato che gli allegati siano stati salvati correttamente.")
    if st.button("Esegui monitoraggio", type="primary", use_container_width=True):
        args = ["--run"]
        if dry_run:
            args.append("--dry-run")
        if archive_saved:
            args.append("--archive-saved")
        if delete_saved:
            args.append("--delete-saved")
        with st.spinner("Controllo email in corso..."):
            code, output = run_script(*args)
        if code == 0:
            st.success("Esecuzione completata.")
        else:
            st.error("Esecuzione terminata con errore.")
        st.code(output or "Nessun output", language="text")

    if st.button("Crea/aggiorna file config", use_container_width=True):
        save_config(cfg)
        st.success("Configurazione salvata.")


tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Configurazione", "Clienti/Pratiche", "Registro", "Log", "Guida rapida"
])

with tab1:
    st.subheader("Configurazione iniziale persistente")
    st.info("Compila questi dati una sola volta. La configurazione resta salvata in monitoraggio_mail_pro_config.json.")
    c1, c2 = st.columns(2)
    with c1:
        cfg["email_account"] = st.text_input("Account Gmail da monitorare", cfg.get("email_account", ""))
        cfg["app_password"] = st.text_input("Password per app Gmail", cfg.get("app_password", ""), type="password")
        cfg["imap_host"] = st.text_input("IMAP host", cfg.get("imap_host", "imap.gmail.com"))
        cfg["imap_port"] = st.number_input("IMAP porta", value=int(cfg.get("imap_port", 993)), min_value=1, max_value=65535)
        cfg["mailbox"] = st.text_input("Mailbox", cfg.get("mailbox", "INBOX"))
    with c2:
        cfg["giorni_da_controllare"] = st.number_input("Giorni da controllare", value=int(cfg.get("giorni_da_controllare", 2)), min_value=1, max_value=365)
        cfg["max_email_per_run"] = st.number_input("Massimo email per esecuzione", value=int(cfg.get("max_email_per_run", 100)), min_value=1, max_value=2000)
        cfg["solo_non_lette"] = st.checkbox("Solo non lette", value=bool(cfg.get("solo_non_lette", False)))
        cfg["evita_duplicati"] = st.checkbox("Evita duplicati con hash", value=bool(cfg.get("evita_duplicati", True)))
        cfg["crea_cliente_automatico"] = st.checkbox("Crea cliente automaticamente", value=bool(cfg.get("crea_cliente_automatico", True)))

    st.divider()
    st.subheader("Cartelle locali/Drive sincronizzate")
    cfg["cartella_base"] = st.text_input("Cartella base allegati abbinati", cfg.get("cartella_base", "MONITORAGGIO MAIL/Mail scaricate"))
    cfg["cartella_da_verificare"] = st.text_input("Cartella temporanea non abbinati", cfg.get("cartella_da_verificare", "MONITORAGGIO MAIL/Da verificare"))
    cfg["cartella_log"] = st.text_input("Cartella log", cfg.get("cartella_log", "MONITORAGGIO MAIL/Log monitoraggio"))
    cfg["cartella_anagrafica"] = st.text_input("Cartella anagrafica", cfg.get("cartella_anagrafica", "MONITORAGGIO MAIL/Anagrafica clienti"))

    st.divider()
    st.subheader("Regole email dopo salvataggio")
    cfg["marca_lette_email_salvate"] = st.checkbox("Marca come lette le email salvate", value=bool(cfg.get("marca_lette_email_salvate", True)))
    cfg["archivia_email_salvate"] = st.checkbox("Archivia automaticamente le email salvate", value=bool(cfg.get("archivia_email_salvate", False)))
    cfg["elimina_email_salvate"] = st.checkbox("Elimina automaticamente le email salvate", value=bool(cfg.get("elimina_email_salvate", False)))
    cfg["cartella_mail_archiviate_imap"] = st.text_input("Cartella IMAP archivio", cfg.get("cartella_mail_archiviate_imap", "[Gmail]/All Mail"))

    st.subheader("Mittenti e parole chiave")
    senders_text = st.text_area("Mittenti monitorati, uno per riga", "\n".join(cfg.get("mittenti_monitorati", DEFAULT_SENDERS)), height=170)
    cfg["mittenti_monitorati"] = [x.strip() for x in senders_text.splitlines() if x.strip()]
    keywords_text = st.text_area("Parole chiave priorità, una per riga", "\n".join(cfg.get("parole_chiave_priorita", DEFAULT_KEYWORDS)), height=170)
    cfg["parole_chiave_priorita"] = [x.strip() for x in keywords_text.splitlines() if x.strip()]

    if st.button("Salva configurazione", type="primary"):
        save_config(cfg)
        st.success("Configurazione salvata. Dalla prossima volta non devi reinserire i dati.")

with tab2:
    st.subheader("Anagrafica clienti/pratiche")
    st.caption("Il sistema usa questa anagrafica per riconoscere l'azienda vera della pratica, non il mittente della mail.")
    aziende = cfg.get("aziende_pratiche", [])
    with st.form("nuova_pratica"):
        c1, c2, c3 = st.columns(3)
        azienda = c1.text_input("Azienda")
        piva = c2.text_input("P.IVA / CF")
        priorita = c3.selectbox("Priorità", ["Alta", "Media", "Bassa"], index=1)
        tokens = st.text_area("Parole di riconoscimento", placeholder="Es. ragione sociale, abbreviazione, P.IVA, amministratore")
        note = st.text_area("Note pratica")
        submitted = st.form_submit_button("Aggiungi cliente/pratica")
        if submitted:
            if not azienda.strip():
                st.error("Inserisci almeno il nome azienda.")
            else:
                aziende.append({
                    "azienda": azienda.strip(), "piva_cf": piva.strip(), "priorita": priorita,
                    "tokens": [x.strip() for x in tokens.replace(",", "\n").splitlines() if x.strip()],
                    "note": note.strip(),
                })
                cfg["aziende_pratiche"] = aziende
                save_config(cfg)
                st.success("Cliente/pratica aggiunto e configurazione salvata.")

    if aziende:
        st.dataframe(pd.DataFrame(aziende), use_container_width=True)
    else:
        st.info("Nessuna pratica inserita. Il sistema potrà comunque creare clienti stimati automaticamente.")

    df_anag = read_csv_safe(ANAGRAFICA_FILE)
    if not df_anag.empty:
        st.subheader("Anagrafica generata automaticamente")
        st.dataframe(df_anag, use_container_width=True)

with tab3:
    st.subheader("Registro monitoraggio")
    df = read_csv_safe(REGISTRO_FILE)
    if df.empty:
        st.info("Registro non ancora presente. Esegui il monitoraggio per generarlo.")
    else:
        st.dataframe(df, use_container_width=True)
        st.download_button("Scarica registro CSV", data=REGISTRO_FILE.read_bytes(), file_name="registro_monitoraggio_mail.csv")

with tab4:
    st.subheader("Log operativo")
    if LOG_FILE.exists():
        st.code(LOG_FILE.read_text(encoding="utf-8", errors="ignore")[-12000:], language="text")
    else:
        st.info("Log non ancora presente.")

with tab5:
    st.markdown("""
### Come si usa

1. Inserisci **account Gmail** e **Password per app Gmail** nella scheda Configurazione.
2. Controlla mittenti monitorati e parole chiave.
3. Inserisci, se vuoi, clienti/pratiche note nella scheda Clienti/Pratiche.
4. Salva la configurazione.
5. Esegui prima in modalità **Simulazione senza salvare**.
6. Quando hai verificato, disattiva la simulazione ed esegui lo scarico reale.
7. Per eliminare o archiviare mail già salvate, attiva l'opzione nella sidebar.

### Struttura cartelle

- `MONITORAGGIO MAIL/Mail scaricate/Azienda/Anno/Mese`
- `MONITORAGGIO MAIL/Da verificare/Temporanea_non_abbinate/Anno/Mese`
- `registro_monitoraggio_mail.csv`
- `anagrafica_clienti_mail.csv`

### Sicurezza

Non caricare password su GitHub. Usa `secrets.toml`, variabili ambiente o compila il file config solo sul computer/hosting privato.
""")
