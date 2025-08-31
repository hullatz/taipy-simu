# app.py
# Taipy-GUI single-file app to load a CSV and generate multiple charts (light theme)
# The CSV is expected to have columns:
# DAUER, ERFASSMONAT, AUFTRAGSART, LAND, WAEHRUNG, AUFTRAGSWERT_CHF, VERKAEUFER

from taipy.gui import Gui, notify
import pandas as pd
from io import StringIO

# ----------------------
# Initial demo data (used until a file is loaded)
# ----------------------
demo_csv = """DAUER,ERFASSMONAT,AUFTRAGSART,LAND,WAEHRUNG,AUFTRAGSWERT_CHF,VERKAEUFER
3,01,EA,VEREINIGTES KOENIGREICH,CHF,31831.86,Joe
8,01,EA,ESTLAND,EUR,114158.32,Joe
1,01,EA,Schweiz,CHF,20600,Joe
11,01,EA,Schweiz,CHF,5356.26,Joe
7,01,EA,Deutschland,EUR,2634.82,Joe
6,01,EA,Frankreich,EUR,2827.72,Jack
"""

# App state variables
path: str = ""  # chosen CSV path
text_paste: str = demo_csv  # area to paste CSV content if preferred

# DataFrames (initialized with demo data)
df: pd.DataFrame = pd.read_csv(StringIO(demo_csv))
# Normalize column names (strip spaces etc.)
df.columns = [str(c).strip() for c in df.columns]

# Filter values (empty means "no filter")
seller_sel: list[str] = []
land_sel: list[str] = []
waehrung_sel: list[str] = []
monat_sel: list[str] = []  # ERFASSMONAT values as strings like "01", "02", ...

# LOVs for selectors (precomputed simple lists)
seller_lov: list[str] = sorted(df["VERKAEUFER"].dropna().astype(str).unique().tolist())
land_lov: list[str] = sorted(df["LAND"].dropna().astype(str).unique().tolist())
waehrung_lov: list[str] = sorted(df["WAEHRUNG"].dropna().astype(str).unique().tolist())
monat_lov: list[str] = sorted(df["ERFASSMONAT"].dropna().astype(str).str.zfill(2).unique().tolist())

# Derived / grouped frames (will be computed in update_groups)
df_filtered = df.copy()
by_country = pd.DataFrame(columns=["LAND", "AUFTRAGSWERT_CHF"])
by_month = pd.DataFrame(columns=["ERFASSMONAT", "AUFTRAGSWERT_CHF"])
by_currency = pd.DataFrame(columns=["WAEHRUNG", "AUFTRAGSWERT_CHF"])
by_seller = pd.DataFrame(columns=["VERKAEUFER", "AUFTRAGSWERT_CHF"])

top_orders = df.sort_values("AUFTRAGSWERT_CHF", ascending=False).head(10)

# -------------- Helpers --------------

def clean_headers(cols):
    return [str(c).replace("\ufeff", "").replace("\u00A0", " ").replace("\u200b", "").strip() for c in cols]


def coerce_dtypes(pdf: pd.DataFrame) -> pd.DataFrame:
    out = pdf.copy()
    out.columns = clean_headers(list(out.columns))
    # Ensure AUFTRAGSWERT_CHF numeric
    if "AUFTRAGSWERT_CHF" in out.columns:
        out["AUFTRAGSWERT_CHF"] = pd.to_numeric(out["AUFTRAGSWERT_CHF"], errors="coerce")
    # DAUER numeric
    if "DAUER" in out.columns:
        out["DAUER"] = pd.to_numeric(out["DAUER"], errors="coerce")
    # ERFASSMONAT as two-digit string for nice ordering
    if "ERFASSMONAT" in out.columns:
        out["ERFASSMONAT"] = out["ERFASSMONAT"].astype(str).str.replace(r"\\.0$", "", regex=True).str.zfill(2)
    # Standardize textual columns to avoid subtle trailing spaces
    for col in ["AUFTRAGSART", "LAND", "WAEHRUNG", "VERKAEUFER"]:
        if col in out.columns:
            out[col] = out[col].astype(str).str.strip()
    return out


def apply_filters(pdf: pd.DataFrame) -> pd.DataFrame:
    out = pdf
    if seller_sel:
        out = out[out["VERKAEUFER"].isin(seller_sel)]
    if land_sel:
        out = out[out["LAND"].isin(land_sel)]
    if waehrung_sel:
        out = out[out["WAEHRUNG"].isin(waehrung_sel)]
    if monat_sel:
        out = out[out["ERFASSMONAT"].isin(monat_sel)]
    return out


def recompute_lovs(state):
    state.seller_lov = sorted(state.df["VERKAEUFER"].dropna().astype(str).unique().tolist())
    state.land_lov = sorted(state.df["LAND"].dropna().astype(str).unique().tolist())
    state.waehrung_lov = sorted(state.df["WAEHRUNG"].dropna().astype(str).unique().tolist())
    state.monat_lov = sorted(state.df["ERFASSMONAT"].dropna().astype(str).astype(str).str.zfill(2).unique().tolist())


def update_groups(state):
    """Recompute filtered and grouped DataFrames based on current filters."""
    base = coerce_dtypes(state.df)

    required = {"DAUER", "ERFASSMONAT", "AUFTRAGSART", "LAND", "WAEHRUNG", "AUFTRAGSWERT_CHF", "VERKAEUFER"}
    missing = [c for c in required if c not in base.columns]
    if missing:
        notify(state, "error", f"Spalten fehlen (nach Bereinigung): {', '.join(missing)}. Erkannt: {list(base.columns)}")
        state.df_filtered = base.copy()
        return

    state.df_filtered = apply_filters(base)

    state.by_country = (
        state.df_filtered.groupby("LAND", as_index=False)["AUFTRAGSWERT_CHF"].sum()
        .sort_values("AUFTRAGSWERT_CHF", ascending=False)
    )
    state.by_month = (
        state.df_filtered.groupby("ERFASSMONAT", as_index=False)["AUFTRAGSWERT_CHF"].sum()
        .sort_values("ERFASSMONAT")
    )
    state.by_currency = (
        state.df_filtered.groupby("WAEHRUNG", as_index=False)["AUFTRAGSWERT_CHF"].sum()
        .sort_values("AUFTRAGSWERT_CHF", ascending=False)
    )
    state.by_seller = (
        state.df_filtered.groupby("VERKAEUFER", as_index=False)["AUFTRAGSWERT_CHF"].sum()
        .sort_values("AUFTRAGSWERT_CHF", ascending=False)
    )

    state.top_orders = state.df_filtered.sort_values("AUFTRAGSWERT_CHF", ascending=False).head(15)

    # refresh LOVs
    recompute_lovs(state)


# -------------- Actions --------------

def on_file_selected(state):
    if not state.path:
        notify(state, "warning", "Bitte eine CSV-Datei auswählen.")
        return
    try:
        new_df = pd.read_csv(state.path, sep=None, engine="python", encoding="utf-8-sig")
        new_df.columns = clean_headers(list(new_df.columns))
        state.df = new_df
        # Reset filters to full LOVs
        state.seller_sel = []
        state.land_sel = []
        state.waehrung_sel = []
        state.monat_sel = []
        update_groups(state)
        notify(state, "success", "CSV geladen und Diagramme aktualisiert.")
    except Exception as e:
        notify(state, "error", f"Fehler beim Laden: {e}")


def on_paste_csv(state):
    try:
        pasted = pd.read_csv(StringIO(state.text_paste), sep=None, engine="python")
        pasted.columns = clean_headers(list(pasted.columns))
        state.df = pasted
        state.seller_sel = []
        state.land_sel = []
        state.waehrung_sel = []
        state.monat_sel = []
        update_groups(state)
        notify(state, "success", "Eingefügter CSV-Text geladen.")
    except Exception as e:
        notify(state, "error", f"Fehler beim Einfügen: {e}")


# Update groups at start
class _Init:
    def on_init(self, state):
        update_groups(state)


init = _Init()

# -------------- UI --------------
page = """
# 📊 Auftrags-Dashboard (CSV)

Lade eine CSV-Datei oder füge CSV-Text ein. Danach kannst du filtern und die Diagramme aktualisieren.

### 1) CSV-Datei laden
Pfad zur CSV-Datei:

<|{path}|file_selector|extensions=.csv|label=Datei auswählen|>

<|Laden|button|on_action=on_file_selected|>

---

### 2) Oder CSV-Text einfügen

<|{text_paste}|input|multiline=True|label=CSV-Text|>

<|Einfügen|button|on_action=on_paste_csv|>

---

### 🔎 Filter

**Verkäufer**

<|{seller_sel}|selector|lov={seller_lov}|multiple|dropdown|>

**Land**

<|{land_sel}|selector|lov={land_lov}|multiple|dropdown|>

**Währung**

<|{waehrung_sel}|selector|lov={waehrung_lov}|multiple|dropdown|>

**Erfassmonat**

<|{monat_sel}|selector|lov={monat_lov}|multiple|dropdown|>

<|Aktualisieren|button|on_action=update_groups|>

---

## 📈 Auswertungen

**Umsatz nach Land (CHF)**

<|{by_country}|chart|type=bar|x=LAND|y=AUFTRAGSWERT_CHF|height=360px|>

**Umsatz nach Monat (CHF)**

<|{by_month}|chart|type=bar|x=ERFASSMONAT|y=AUFTRAGSWERT_CHF|height=360px|>

**Umsatz nach Währung (CHF)**

<|{by_currency}|chart|type=bar|x=WAEHRUNG|y=AUFTRAGSWERT_CHF|height=320px|>

**Umsatz nach Verkäufer (CHF)**

<|{by_seller}|chart|type=bar|x=VERKAEUFER|y=AUFTRAGSWERT_CHF|height=320px|>

**Dauer vs. Auftragswert (Scatter)**

<|{df_filtered}|chart|type=scatter|x=DAUER|y=AUFTRAGSWERT_CHF|height=360px|>

**Top-15 Aufträge (CHF)**

<|{top_orders}|table|page_size=15|>

---

## 🔢 Rohdaten

<|{df_filtered}|table|page_size=10|>

"""

# -------------- Run --------------
import os
if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    Gui(page=page).run(title="Produktionsplanung – Was-wäre-wenn",
                       dark_mode=False, host="0.0.0.0", port=port)
