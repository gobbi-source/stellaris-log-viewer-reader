# Stellaris Log Viewer

Visualizzatore grafico (PyQt6) per l'`error.log` di Stellaris, pensato per chi usa o sviluppa mod.

*A PyQt6 viewer for Stellaris `error.log` files. The interface is in Italian.*

## Funzionalità
- Filtri per categoria, divisi in **Errori** e **Warning**, con conteggi.
- Avviso quando un file non viene letto correttamente (`Expected format is "key={"`) o un componente è sconosciuto.
- Colonna **Cascata**: causa probabile, errori vicini e conseguenze (nascondibili).
- Ricerca testuale, dettaglio del messaggio, drag and drop, ricarica.

## Installazione
Serve Python 3.9 o successivo.

```bash
git clone <URL-del-repository>
cd stellaris-log-viewer
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Uso
```bash
python stellaris_log_viewer.py                      # poi "Apri…"
python stellaris_log_viewer.py percorso/error.log
```

Posizione abituale del log:

| Sistema | Percorso |
|---|---|
| Windows | `Documenti\Paradox Interactive\Stellaris\logs\error.log` |
| Linux | `~/.local/share/Paradox Interactive/Stellaris/logs/error.log` |
| macOS | `~/Documents/Paradox Interactive/Stellaris/logs/error.log` |

## Limiti
Il rilevamento della cascata è un'euristica: cerca le chiavi perse e gli errori entro 40 righe dalla rottura. Verifica sempre nel file indicato.

## Contribuire
Segnalazioni e merge request sono benvenute. Per un errore classificato male, allega le righe del log (senza percorsi o dati personali).

Per aggiungere una categoria, inserisci una riga in `RULES`: vince la prima regola che corrisponde.

## Licenza
[GPL-3.0-or-later](LICENSE).

Progetto amatoriale non affiliato a Paradox Interactive. Stellaris è un marchio di Paradox Interactive AB.
