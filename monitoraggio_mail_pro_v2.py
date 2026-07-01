#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Monitoraggio Mail Pro v2

Funzioni principali:
- scarica piu' email e piu' allegati da Gmail via IMAP;
- monitora solo mittenti configurati;
- riconosce automaticamente azienda/pratica da oggetto, corpo e nome allegati;
- crea automaticamente cliente in anagrafica se riconosciuto o stimato;
- abbina documenti alla cartella cliente / anno / mese;
- se non riesce ad abbinare, salva in cartella temporanea "Da verificare";
- evita duplicati con hash SHA256;
- mantiene configurazione persistente: la compili la prima volta e poi non devi reinserirla;
- aggiorna registro CSV;
- puo' archiviare o eliminare le email salvate, ma solo se configurato esplicitamente.

Uso rapido:
    python monitoraggio_mail_pro_v2.py --setup
    python monitoraggio_mail_pro_v2.py --run
    python monitoraggio_mail_pro_v2.py --run --dry-run
    python monitoraggio_mail_pro_v2.py --run --delete-saved

Nota sicurezza:
Non inserire password nel codice. Usa una password per app Gmail nel file JSON creato da --setup.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import email
import hashlib
import imaplib
import json
import re
from dataclasses import dataclass, asdict
from email.header import decode_header
from email.message import Message
from pathlib import Path
from typing import Iterable, Optional

APP_NAME = "Monitoraggio Mail Pro v2"
CONFIG_FILE = "monitoraggio_mail_pro_config.json"
REGISTRO_FILE = "registro_monitoraggio_mail.csv"
ANAGRAFICA_FILE = "anagrafica_clienti_mail.csv"
HASH_DB_FILE = "hash_allegati_salvati.json"
PROCESSED_DB_FILE = "email_elaborate.json"
LOG_FILE = "log_monitoraggio_mail.txt"

DEFAULT_CONFIG = {
    "imap_host": "imap.gmail.com",
    "imap_port": 993,
    "email_account": "INSERISCI_LA_TUA_EMAIL",
    "app_password": "INSERISCI_PASSWORD_APP_GMAIL",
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
    "mittenti_monitorati": [
        "elibetty731@gmail.com",
        "valentinaboratto82@gmail.com",
        "stefano.faraone@eurofintechsrl.it",
        "praticheBS@proton.me",
        "sergio.pedolazzi@katudi.it",
        "paolo.baldinelli@katudi.it",
        "pratiche@katudi.it",
        "niccolo.sovico@ener2crowd.com"
    ],
    "parole_chiave_priorita": [
        "contratto", "fattura", "pagamento", "delibera", "kyc",
        "documentazione", "firma", "pratica", "finanziamento",
        "richiesta", "integrazione", "bilancio", "visura",
        "centrale rischi", "business plan", "dscr"
    ],
    "aziende_pratiche": [
        {
            "azienda": "ESEMPIO SRL",
            "piva_cf": "00000000000",
            "parole_riconoscimento": ["esempio srl", "esempio", "00000000000"],
            "priorita": "Media",
            "note": "Sostituire con anagrafica reale"
        }
    ]
}

@dataclass
class EmailElaborata:
    data: str
    message_id: str
    uid_imap: str
    mittente: str
    oggetto: str
    azienda: str
    piva_cf: str
    priorita: str
    percorso: str
    allegati: str
    hash_allegati: str
    stato: str
    azione_mail: str
    note: str


def now_str() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    line = f"[{now_str()}] {msg}"
    print(line)
    try:
        Path(LOG_FILE).parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_json(path: str, default):
    p = Path(path)
    if not p.exists():
        return default
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def setup() -> None:
    if not Path(CONFIG_FILE).exists():
        save_json(CONFIG_FILE, DEFAULT_CONFIG)
        log(f"Creato {CONFIG_FILE}. Compila email_account e app_password una sola volta.")
    else:
        log(f"{CONFIG_FILE} esiste gia': non lo sovrascrivo.")
    for folder_key in ["cartella_base", "cartella_da_verificare", "cartella_log", "cartella_anagrafica"]:
        Path(DEFAULT_CONFIG[folder_key]).mkdir(parents=True, exist_ok=True)
    ensure_csv_headers()
    log("Setup completato. Ora compila il JSON e poi esegui: python monitoraggio_mail_pro_v2.py --run")


def load_config() -> dict:
    if not Path(CONFIG_FILE).exists():
        setup()
    config = load_json(CONFIG_FILE, DEFAULT_CONFIG)
    return config


def ensure_dirs(config: dict) -> None:
    for key in ["cartella_base", "cartella_da_verificare", "cartella_log", "cartella_anagrafica"]:
        Path(config[key]).mkdir(parents=True, exist_ok=True)


def ensure_csv_headers() -> None:
    if not Path(REGISTRO_FILE).exists():
        with open(REGISTRO_FILE, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["data", "message_id", "uid_imap", "mittente", "oggetto", "azienda", "piva_cf", "priorita", "percorso", "allegati", "hash_allegati", "stato", "azione_mail", "note"])
    if not Path(ANAGRAFICA_FILE).exists():
        with open(ANAGRAFICA_FILE, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["azienda", "piva_cf", "parole_riconoscimento", "origine", "data_creazione", "note"])


def clean_filename(value: str, max_len: int = 120) -> str:
    value = re.sub(r"[\\/:*?\"<>|]+", "_", str(value))
    value = re.sub(r"\s+", " ", value).strip()
    return (value[:max_len] or "Senza_nome").strip(" .")


def decode_text(value: Optional[str]) -> str:
    if not value:
        return ""
    decoded = []
    for text, charset in decode_header(value):
        if isinstance(text, bytes):
            decoded.append(text.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(text)
    return "".join(decoded)


def get_sender(message: Message) -> str:
    return decode_text(message.get("From", ""))


def get_subject(message: Message) -> str:
    return decode_text(message.get("Subject", ""))


def get_message_id(message: Message) -> str:
    return decode_text(message.get("Message-ID", "")) or hashlib.sha256(str(message).encode("utf-8", errors="ignore")).hexdigest()[:24]


def extract_body(message: Message) -> str:
    parts = []
    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))
            if "attachment" in disposition.lower():
                continue
            if content_type in ("text/plain", "text/html"):
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    text = payload.decode(charset, errors="replace")
                    if content_type == "text/html":
                        text = re.sub(r"<[^>]+>", " ", text)
                    parts.append(text)
    else:
        payload = message.get_payload(decode=True)
        if payload:
            charset = message.get_content_charset() or "utf-8"
            parts.append(payload.decode(charset, errors="replace"))
    return "\n".join(parts)


def attachments(message: Message) -> Iterable[tuple[str, bytes]]:
    for part in message.walk():
        disposition = str(part.get("Content-Disposition", ""))
        filename = part.get_filename()
        if filename or "attachment" in disposition.lower():
            raw_name = decode_text(filename or "allegato")
            payload = part.get_payload(decode=True)
            if payload:
                yield raw_name, payload


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sender_is_monitored(sender: str, config: dict) -> bool:
    s = sender.lower()
    return any(addr.lower() in s for addr in config.get("mittenti_monitorati", []))


def detect_priority(text: str, config: dict, fallback: str = "Bassa") -> str:
    lower = text.lower()
    hits = [k for k in config.get("parole_chiave_priorita", []) if k.lower() in lower]
    if len(hits) >= 2:
        return "Alta"
    if len(hits) == 1:
        return "Media"
    return fallback


def detect_company(text: str, config: dict) -> tuple[str, str, str, str]:
    lower = text.lower()
    best = None
    best_score = 0
    for item in config.get("aziende_pratiche", []):
        tokens = item.get("parole_riconoscimento") or []
        if isinstance(tokens, str):
            tokens = [x.strip() for x in tokens.split(",") if x.strip()]
        score = 0
        for token in tokens + [item.get("azienda", ""), item.get("piva_cf", "")]:
            token = str(token).strip().lower()
            if token and token in lower:
                score += max(1, len(token) // 6)
        if score > best_score:
            best = item
            best_score = score
    if best and best_score > 0:
        return best.get("azienda", "Da verificare"), best.get("piva_cf", ""), best.get("priorita", "Media"), "riconosciuta"
    guessed, piva = guess_company_name(text)
    if guessed:
        return guessed, piva, "Media", "stimata_da_testo"
    return "Da verificare", "", "Media", "da_verificare"


def guess_company_name(text: str) -> tuple[Optional[str], str]:
    t = text.upper()
    patterns = [
        r"\b([A-ZÀ-Ü0-9][A-ZÀ-Ü0-9 '&.\-]{2,80}\s+(?:S\.R\.L\.|SRL|S\.P\.A\.|SPA|SNC|SAS|COOP))\b",
        r"\b(?:AZIENDA|CLIENTE|SOCIETA'|SOCIETÀ|PRATICA)\s*[:\-]\s*([A-ZÀ-Ü0-9][A-ZÀ-Ü0-9 '&.\-]{2,80})\b",
    ]
    for pattern in patterns:
        matches = re.findall(pattern, t)
        if matches:
            return clean_filename(matches[0].title()), ""
    piva = re.search(r"\b(?:P\.?\s*IVA|PARTITA\s+IVA|PIVA)\s*[:\-]?\s*(\d{11})\b", t)
    if piva:
        return f"PIVA_{piva.group(1)}", piva.group(1)
    return None, ""


def load_anagrafica_names() -> set[str]:
    names = set()
    if Path(ANAGRAFICA_FILE).exists():
        with open(ANAGRAFICA_FILE, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=";")
            for row in reader:
                if row.get("azienda"):
                    names.add(row["azienda"].strip().lower())
    return names


def create_customer_if_needed(azienda: str, piva_cf: str, status: str, config: dict) -> None:
    if not config.get("crea_cliente_automatico", True):
        return
    if not azienda or azienda.lower() == "da verificare":
        return
    existing = load_anagrafica_names()
    if azienda.strip().lower() in existing:
        return
    with open(ANAGRAFICA_FILE, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([azienda, piva_cf, azienda, status, now_str(), "Creato automaticamente da scarico mail"])
    Path(config["cartella_anagrafica"]).mkdir(parents=True, exist_ok=True)
    log(f"Cliente creato in anagrafica: {azienda}")


def target_folder(base: Path, verify_base: Path, azienda: str, status: str, date_obj: dt.datetime) -> Path:
    if status == "da_verificare":
        folder = verify_base / "Temporanea_non_abbinate" / date_obj.strftime("%Y") / date_obj.strftime("%m")
    else:
        folder = base / clean_filename(azienda) / date_obj.strftime("%Y") / date_obj.strftime("%m")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def build_dest_name(original_name: str, azienda: str, date_obj: dt.datetime) -> str:
    original = clean_filename(original_name)
    return f"{date_obj.strftime('%Y-%m-%d')}_{clean_filename(azienda, 60)}_{original}"


def save_attachment(folder: Path, data: bytes, original_name: str, azienda: str, date_obj: dt.datetime, hash_db: dict, config: dict) -> tuple[Optional[Path], str, str]:
    h = file_hash(data)
    if config.get("evita_duplicati", True) and h in hash_db:
        return None, h, "duplicato"
    dest = folder / build_dest_name(original_name, azienda, date_obj)
    counter = 1
    while dest.exists():
        dest = folder / f"{dest.stem}_{counter}{dest.suffix}"
        counter += 1
    with open(dest, "wb") as f:
        f.write(data)
    hash_db[h] = str(dest)
    return dest, h, "salvato"


def append_registry(row: EmailElaborata) -> None:
    ensure_csv_headers()
    with open(REGISTRO_FILE, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(row).keys()), delimiter=";")
        writer.writerow(asdict(row))


def imap_search_query(config: dict) -> str:
    since = (dt.date.today() - dt.timedelta(days=int(config.get("giorni_da_controllare", 2)))).strftime("%d-%b-%Y")
    status = "UNSEEN " if config.get("solo_non_lette") else ""
    return f"({status}SINCE {since})"


def connect_imap(config: dict) -> imaplib.IMAP4_SSL:
    mail = imaplib.IMAP4_SSL(config["imap_host"], int(config.get("imap_port", 993)))
    mail.login(config["email_account"], config["app_password"])
    mail.select(config.get("mailbox", "INBOX"))
    return mail


def parsed_message_date(message: Message) -> dt.datetime:
    msg_date = message.get("Date")
    try:
        parsed = email.utils.parsedate_to_datetime(msg_date) if msg_date else dt.datetime.now()
        if parsed.tzinfo:
            parsed = parsed.astimezone().replace(tzinfo=None)
        return parsed
    except Exception:
        return dt.datetime.now()


def process_message(raw_email: bytes, uid: str, config: dict, hash_db: dict, dry_run: bool = False) -> Optional[EmailElaborata]:
    message = email.message_from_bytes(raw_email)
    sender = get_sender(message)
    subject = get_subject(message)
    message_id = get_message_id(message)
    if not sender_is_monitored(sender, config):
        return None
    body = extract_body(message)
    att_list = list(attachments(message))
    if not att_list:
        return None
    attachment_names = " ".join(name for name, _ in att_list)
    full_text = f"{subject}\n{body}\n{attachment_names}"
    azienda, piva_cf, priority_from_company, status = detect_company(full_text, config)
    priority = detect_priority(full_text, config, fallback=priority_from_company)
    parsed_date = parsed_message_date(message)
    base = Path(config["cartella_base"])
    verify_base = Path(config["cartella_da_verificare"])
    folder = target_folder(base, verify_base, azienda, status if status == "da_verificare" else "ok", parsed_date)
    create_customer_if_needed(azienda, piva_cf, status, config)
    saved, hashes, notes = [], [], []
    for filename, data in att_list:
        if dry_run:
            h = file_hash(data)
            saved.append(str(folder / build_dest_name(filename, azienda, parsed_date)))
            hashes.append(h)
            notes.append("simulato")
        else:
            saved_path, h, state = save_attachment(folder, data, filename, azienda, parsed_date, hash_db, config)
            hashes.append(h)
            notes.append(state)
            if saved_path:
                saved.append(str(saved_path))
    if not saved and all(n == "duplicato" for n in notes):
        stato = "duplicato_non_risalvato"
    else:
        stato = status
    row = EmailElaborata(
        data=parsed_date.strftime("%Y-%m-%d %H:%M:%S"),
        message_id=message_id,
        uid_imap=uid,
        mittente=sender,
        oggetto=subject,
        azienda=azienda,
        piva_cf=piva_cf,
        priorita=priority,
        percorso=str(folder),
        allegati=" | ".join(saved),
        hash_allegati=" | ".join(hashes),
        stato=stato,
        azione_mail="nessuna",
        note="; ".join(notes) if notes else ""
    )
    if not dry_run:
        append_registry(row)
    return row


def mark_mail_after_save(mail: imaplib.IMAP4_SSL, uid: bytes, config: dict, force_delete: bool = False, force_archive: bool = False) -> str:
    uid_s = uid.decode() if isinstance(uid, bytes) else str(uid)
    if config.get("marca_lette_email_salvate", True):
        mail.uid("STORE", uid_s, "+FLAGS", "(\\Seen)")
    if force_delete or config.get("elimina_email_salvate", False):
        mail.uid("STORE", uid_s, "+FLAGS", "(\\Deleted)")
        return "eliminata"
    if force_archive or config.get("archivia_email_salvate", False):
        # In Gmail, rimuovere INBOX archivia la mail in Tutti i messaggi.
        mail.uid("STORE", uid_s, "-X-GM-LABELS", "(\\Inbox)")
        return "archiviata"
    return "marcata_letta"


def run(dry_run: bool = False, force_delete: bool = False, force_archive: bool = False) -> None:
    config = load_config()
    ensure_dirs(config)
    ensure_csv_headers()
    if "INSERISCI" in config.get("email_account", "") or "INSERISCI" in config.get("app_password", ""):
        log("Configurazione incompleta. Apri monitoraggio_mail_pro_config.json e compila email_account e app_password.")
        return
    hash_db = load_json(HASH_DB_FILE, {})
    processed_db = load_json(PROCESSED_DB_FILE, {})
    results = []
    mail = None
    try:
        mail = connect_imap(config)
        query = imap_search_query(config)
        status, data = mail.uid("SEARCH", None, query)
        if status != "OK":
            log("Ricerca IMAP fallita.")
            return
        uids = data[0].split()[: int(config.get("max_email_per_run", 100))]
        log(f"Email trovate da controllare: {len(uids)}")
        for uid in uids:
            uid_s = uid.decode()
            if processed_db.get(uid_s):
                continue
            status, msg_data = mail.uid("FETCH", uid, "(RFC822)")
            if status != "OK":
                continue
            row = None
            for part in msg_data:
                if isinstance(part, tuple):
                    row = process_message(part[1], uid_s, config, hash_db, dry_run=dry_run)
                    break
            if row:
                action = "nessuna"
                if not dry_run and row.allegati:
                    action = mark_mail_after_save(mail, uid, config, force_delete=force_delete, force_archive=force_archive)
                    row.azione_mail = action
                processed_db[uid_s] = {"data": now_str(), "azienda": row.azienda, "oggetto": row.oggetto, "azione_mail": action}
                results.append(row)
                log(f"OK: {row.azienda} | {row.oggetto} | {row.stato} | mail: {action}")
        if not dry_run and (force_delete or config.get("elimina_email_salvate", False)):
            mail.expunge()
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass
    if not dry_run:
        save_json(HASH_DB_FILE, hash_db)
        save_json(PROCESSED_DB_FILE, processed_db)
    log(f"Elaborazione completata. Email con allegati gestite: {len(results)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--setup", action="store_true", help="Crea configurazione, cartelle e CSV iniziali")
    parser.add_argument("--run", action="store_true", help="Esegue il monitoraggio")
    parser.add_argument("--dry-run", action="store_true", help="Simula senza salvare allegati o modificare email")
    parser.add_argument("--delete-saved", action="store_true", help="Elimina solo le email da cui sono stati salvati allegati in questo run")
    parser.add_argument("--archive-saved", action="store_true", help="Archivia solo le email da cui sono stati salvati allegati in questo run")
    args = parser.parse_args()
    if args.setup:
        setup()
    if args.run:
        run(dry_run=args.dry_run, force_delete=args.delete_saved, force_archive=args.archive_saved)
    if not args.setup and not args.run:
        parser.print_help()


if __name__ == "__main__":
    main()
