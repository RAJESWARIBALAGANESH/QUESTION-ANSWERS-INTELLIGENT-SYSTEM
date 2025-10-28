import os
import re
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
try:
    import psycopg2
    from psycopg2 import sql
    PSYCOPG2_AVAILABLE = True
except Exception:
    PSYCOPG2_AVAILABLE = False
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "qapro",  
    "user": "postgres",             
    "password": "postgres"          
}
AGRI_CSV = r"C:\Users\RAJESWARI\Downloads\Area-and-Production-of-Vegetables-during-2020-21.csv"
RAINFALL_CSV = r"C:\Users\RAJESWARI\Downloads\rainfall_by_districts_2019.csv"
def safe_float(x):
    try:
        return float(x)
    except Exception:
        return None

def try_connect():
    if not PSYCOPG2_AVAILABLE:
        return None
    try:
        conn = psycopg2.connect(
            host=DB_CONFIG["localhost"],
            port=DB_CONFIG["5432"],
            database=DB_CONFIG["qapro"],
            user=DB_CONFIG["postgres"],
            password=DB_CONFIG["postgres"]
        )
        return conn
    except Exception as e:
        return None
def load_and_clean_agri(csv_path):
    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]
    mapping_candidates = {
        'state': None,
        'district': None,
    }
    colmap = {}
    for col in df.columns:
        lc = col.lower()
        if 'state' in lc:
            colmap[col] = 'state'
        elif 'district' in lc:
            colmap[col] = 'district'
        elif 'potato' in lc and 'area' in lc:
            colmap[col] = 'potato_area'
        elif 'potato' in lc and ('production' in lc or 'tonne' in lc):
            colmap[col] = 'potato_production'
        elif 'other' in lc and 'area' in lc:
            colmap[col] = 'other_area'
        elif 'other' in lc and ('production' in lc or 'tonne' in lc):
            colmap[col] = 'other_production'
    df = df.rename(columns=colmap)
    expected = ['state','district','potato_area','potato_production','other_area','other_production']
    for c in expected:
        if c not in df.columns:
            df[c] = None
    df['potato_area'] = df['potato_area'].apply(safe_float)
    df['potato_production'] = df['potato_production'].apply(safe_float)
    df['other_area'] = df['other_area'].apply(safe_float)
    df['other_production'] = df['other_production'].apply(safe_float)
    # strip strings
    df['state'] = df['state'].astype(str).str.strip()
    df['district'] = df['district'].astype(str).str.strip()
    return df[expected]
def load_and_clean_rainfall(csv_path):
    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]
    colmap = {}
    for col in df.columns:
        lc = col.lower()
        if lc.startswith('s.no') or 's.no' in lc or lc == 's.no' or lc == 's no':
            colmap[col] = 's_no'
        elif 'district' in lc:
            colmap[col] = 'district'
        elif 'south west' in lc or 'sw monsoon' in lc or "south west monsoon" in lc:
            if 'actual' in lc:
                colmap[col] = 'actual_sw'
            elif 'normal' in lc:
                colmap[col] = 'normal_sw'
        elif 'north east' in lc or 'ne monsoon' in lc:
            if 'actual' in lc:
                colmap[col] = 'actual_ne'
            elif 'normal' in lc:
                colmap[col] = 'normal_ne'
        elif 'winter' in lc:
            if 'actual' in lc:
                colmap[col] = 'actual_winter'
            elif 'normal' in lc:
                colmap[col] = 'normal_winter'
        elif 'hot weather' in lc:
            if 'actual' in lc:
                colmap[col] = 'actual_hot'
            elif 'normal' in lc:
                colmap[col] = 'normal_hot'
        elif 'total actual' in lc:
            colmap[col] = 'total_actual'
        elif 'total normal' in lc or 'total normal' in lc:
            colmap[col] = 'total_normal'
    df = df.rename(columns=colmap)
    expected = ['s_no','district','actual_sw','normal_sw','actual_ne','normal_ne',
                'actual_winter','normal_winter','actual_hot','normal_hot','total_actual','total_normal']
    for c in expected:
        if c not in df.columns:
            df[c] = None
    for c in expected:
        if c not in ['s_no','district']:
            df[c] = df[c].apply(safe_float)
    df['district'] = df['district'].astype(str).str.strip()
    return df[expected]
def ensure_tables_and_load(conn, agri_df, rain_df):
    """Create tables if not exists and load CSV data if tables empty"""
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS agriculture_data (
            state TEXT,
            district TEXT,
            potato_area DOUBLE PRECISION,
            potato_production DOUBLE PRECISION,
            other_area DOUBLE PRECISION,
            other_production DOUBLE PRECISION
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rainfall_data (
            s_no INTEGER,
            district TEXT,
            actual_sw DOUBLE PRECISION,
            normal_sw DOUBLE PRECISION,
            actual_ne DOUBLE PRECISION,
            normal_ne DOUBLE PRECISION,
            actual_winter DOUBLE PRECISION,
            normal_winter DOUBLE PRECISION,
            actual_hot DOUBLE PRECISION,
            normal_hot DOUBLE PRECISION,
            total_actual DOUBLE PRECISION,
            total_normal DOUBLE PRECISION
        );
    """)
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM agriculture_data;")
    ag_count = cur.fetchone()[0]
    if ag_count == 0 and not agri_df.empty:
        insert_ag = """
            INSERT INTO agriculture_data (state,district,potato_area,potato_production,other_area,other_production)
            VALUES (%s,%s,%s,%s,%s,%s)
        """
        for _, row in agri_df.iterrows():
            cur.execute(insert_ag, (row['state'], row['district'], row['potato_area'],
                                    row['potato_production'], row['other_area'], row['other_production']))
        conn.commit()
    cur.execute("SELECT COUNT(*) FROM rainfall_data;")
    r_count = cur.fetchone()[0]
    if r_count == 0 and not rain_df.empty:
        insert_r = """
            INSERT INTO rainfall_data (s_no,district,actual_sw,normal_sw,actual_ne,normal_ne,
                                      actual_winter,normal_winter,actual_hot,normal_hot,total_actual,total_normal)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """
        for _, row in rain_df.iterrows():
            cur.execute(insert_r, (
                safe_float(row['s_no']), row['district'], row['actual_sw'], row['normal_sw'],
                row['actual_ne'], row['normal_ne'], row['actual_winter'], row['normal_winter'],
                row['actual_hot'], row['normal_hot'], row['total_actual'], row['total_normal']
            ))
        conn.commit()
    cur.close()
class QASystem:
    def __init__(self, use_db=False):
        if not os.path.exists(AGRI_CSV) or not os.path.exists(RAINFALL_CSV):
            raise FileNotFoundError("Expected CSV files not found. Place AGRI and RAINFALL CSVs next to this script.")
        self.agri_df = load_and_clean_agri(AGRI_CSV)
        self.rain_df = load_and_clean_rainfall(RAINFALL_CSV)
        self.use_db = False
        self.conn = None
        if use_db:
            conn = try_connect()
            if conn:
                try:
                    ensure_tables_and_load(conn, self.agri_df, self.rain_df)
                    self.conn = conn
                    self.use_db = True
                except Exception:
                    try:
                        conn.close()
                    except Exception:
                        pass
                    self.conn = None
                    self.use_db = False
    def close(self):
        if self.conn:
            self.conn.close()
    def run_sql(self, sql_text, params=None):
        if not self.use_db:
            raise RuntimeError("DB not available")
        cur = self.conn.cursor()
        cur.execute(sql_text, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows
    def total_rainfall(self):
        if self.use_db:
            rows = self.run_sql("SELECT SUM(total_actual) FROM rainfall_data;")
            total = rows[0][0]
        else:
            total = self.rain_df['total_actual'].dropna().sum()
        return total, "rainfall_data"
    def highest_rainfall(self, top_n=1):
        if self.use_db:
            rows = self.run_sql("""
                SELECT district, total_actual FROM rainfall_data
                ORDER BY total_actual DESC LIMIT %s;
            """, (top_n,))
            return rows, "rainfall_data"
        else:
            df = self.rain_df[['district','total_actual']].dropna().sort_values('total_actual', ascending=False)
            rows = list(df.head(top_n).itertuples(index=False, name=None))
            return rows, "rainfall_csv"
    def rainfall_vs_normal(self):
        if self.use_db:
            rows = self.run_sql("SELECT district, total_actual, total_normal FROM rainfall_data;")
            return rows, "rainfall_data"
        else:
            rows = list(self.rain_df[['district','total_actual','total_normal']].itertuples(index=False, name=None))
            return rows, "rainfall_csv"
    def seasonal_distribution(self):
        cols = ['district','actual_sw','actual_ne','actual_winter','actual_hot','total_actual']
        if self.use_db:
            rows = self.run_sql("""
                SELECT district, actual_sw, actual_ne, actual_winter, actual_hot, total_actual
                FROM rainfall_data ORDER BY total_actual DESC;
            """)
            return rows, "rainfall_data"
        else:
            rows = list(self.rain_df[cols].itertuples(index=False, name=None))
            return rows, "rainfall_csv"
    def highest_potato(self, top_n=5):
        if self.use_db:
            rows = self.run_sql("""
                SELECT district, potato_production FROM agriculture_data
                ORDER BY potato_production DESC NULLS LAST LIMIT %s;
            """, (top_n,))
            return rows, "agriculture_data"
        else:
            df = self.agri_df[['district','potato_production']].dropna().sort_values('potato_production', ascending=False)
            rows = list(df.head(top_n).itertuples(index=False, name=None))
            return rows, "agri_csv"
    def highest_other_veg(self, top_n=5):
        if self.use_db:
            rows = self.run_sql("""
                SELECT district, other_production FROM agriculture_data
                ORDER BY other_production DESC NULLS LAST LIMIT %s;
            """, (top_n,))
            return rows, "agriculture_data"
        else:
            df = self.agri_df[['district','other_production']].dropna().sort_values('other_production', ascending=False)
            rows = list(df.head(top_n).itertuples(index=False, name=None))
            return rows, "agri_csv"
    def potato_yield(self):
        if self.use_db:
            rows = self.run_sql("""
                SELECT district,
                       (potato_production / NULLIF(potato_area,0))::numeric(10,2) as yield,
                       potato_production, potato_area
                FROM agriculture_data
                ORDER BY yield DESC NULLS LAST;
            """)
            return rows, "agriculture_data"
        else:
            df = self.agri_df.copy()
            df['yield'] = df.apply(lambda r: (r['potato_production']/r['potato_area']) if r['potato_area'] else None, axis=1)
            df = df[['district','yield','potato_production','potato_area']].sort_values('yield', ascending=False)
            rows = list(df.itertuples(index=False, name=None))
            return rows, "agri_csv"
    def total_production_ranking(self):
        if self.use_db:
            rows = self.run_sql("""
                SELECT district, COALESCE(potato_production,0)+COALESCE(other_production,0) as total_prod
                FROM agriculture_data
                ORDER BY total_prod DESC;
            """)
            return rows, "agriculture_data"
        else:
            df = self.agri_df.copy()
            df['total_prod'] = df['potato_production'].fillna(0) + df['other_production'].fillna(0)
            rows = list(df[['district','total_prod']].sort_values('total_prod', ascending=False).itertuples(index=False, name=None))
            return rows, "agri_csv"
class QAAppUI:
    def __init__(self, root):
        self.root = root
        root.title("Intelligent Q&A System — Agriculture & Rainfall")
        root.geometry("1100x700")
        self.qasys = QASystem(use_db=True) 
        self.canvas_widget = None
        frm_top = ttk.Frame(root, padding=10)
        frm_top.pack(fill='x')
        ttk.Label(frm_top, text="Enter question (e.g. 'Total rainfall', 'Highest potato production', 'Show rainfall chart')", font=("Segoe UI", 11)).pack(anchor='w', pady=4)
        self.query_var = tk.StringVar()
        entry = ttk.Entry(frm_top, textvariable=self.query_var, width=110)
        entry.pack(side='left', padx=4)
        ttk.Button(frm_top, text="Ask", command=self.on_ask).pack(side='left', padx=6)
        ttk.Button(frm_top, text="Clear", command=self.clear_output).pack(side='left', padx=6)
        frm_mid = ttk.Frame(root, padding=10)
        frm_mid.pack(fill='both', expand=True)
        self.txt = tk.Text(frm_mid, width=60, wrap='word', font=("Consolas", 10))
        self.txt.pack(side='left', fill='both', expand=False)
        self.chart_frame = ttk.Frame(frm_mid)
        self.chart_frame.pack(side='left', fill='both', expand=True, padx=10)
        frm_bot = ttk.Frame(root, padding=8)
        frm_bot.pack(fill='x')
        mode = "Connected to PostgreSQL" if self.qasys.use_db else "CSV-only mode (Postgres not available or connection failed)"
        ttk.Label(frm_bot, text=f"Mode: {mode}", foreground='blue').pack(anchor='w')
        self.txt.insert('1.0', "Ready. Try sample questions:\n"
                               "• Total rainfall\n"
                               "• Highest rainfall\n"
                               "• Show rainfall chart\n"
                               "• Average rainfall\n"
                               "• Highest potato production\n"
                               "• Potato yield analysis\n"
                               "• Production share (pie)\n")
    def clear_output(self):
        self.txt.delete('1.0', tk.END)
        if self.canvas_widget:
            try:
                self.canvas_widget.get_tk_widget().destroy()
            except Exception:
                pass
            self.canvas_widget = None

    def embed_figure(self, fig):
        if self.canvas_widget:
            try:
                self.canvas_widget.get_tk_widget().destroy()
            except Exception:
                pass
            self.canvas_widget = None
        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        widget = canvas.get_tk_widget()
        widget.pack(fill='both', expand=True)
        self.canvas_widget = canvas
    def on_ask(self):
        q = self.query_var.get().strip()
        if not q:
            messagebox.showwarning("Empty", "Please enter a question.")
            return
        self.process_question(q)
    def process_question(self, q):
        ql = q.lower()
        self.txt.delete('1.0', tk.END)
        try:
            if re.search(r'\b(total).*rainfall\b', ql) or ('total rainfall' in ql) or ('total actual' in ql):
                total, src = self.qasys.total_rainfall()
                self.txt.insert(tk.END, f"Total actual rainfall: {total:.2f} mm\n(source: {src})")
                return
            if re.search(r'\b(highest|max).*rainfall\b', ql) or 'highest rainfall' in ql:
                rows, src = self.qasys.highest_rainfall(top_n=5)
                self.txt.insert(tk.END, f"Top rainfall districts (by total actual):\n")
                for r in rows:
                    self.txt.insert(tk.END, f"• {r[0]} — {r[1]:.2f} mm\n")
                self.txt.insert(tk.END, f"(source: {src})")
                # show small bar chart
                districts = [r[0] for r in rows]
                vals = [r[1] for r in rows]
                fig, ax = plt.subplots(figsize=(6,3.5))
                ax.barh(districts[::-1], vals[::-1])
                ax.set_xlabel("Total Actual Rainfall (mm)")
                ax.set_title("Top rainfall districts")
                plt.tight_layout()
                self.embed_figure(fig)
                return
            if re.search(r'\b(compare|chart|show).*(rainfall|total_actual|total)\b', ql) or ('show rainfall chart' in ql) or ('compare rainfall' in ql):
                rows, src = self.qasys.rainfall_vs_normal()
                districts = [r[0] for r in rows]
                actual = [r[1] if r[1] is not None else 0 for r in rows]
                normal = [r[2] if r[2] is not None else 0 for r in rows]
                self.txt.insert(tk.END, f"Displayed Actual vs Normal rainfall for each district. (source: {src})")
                fig, ax = plt.subplots(figsize=(7,5))
                x = range(len(districts))
                ax.bar([i-0.2 for i in x], actual, width=0.4, label='Actual')
                ax.bar([i+0.2 for i in x], normal, width=0.4, label='Normal')
                ax.set_xticks(x)
                ax.set_xticklabels(districts, rotation=45, ha='right')
                ax.set_ylabel("Rainfall (mm)")
                ax.set_title("Actual vs Normal Total Rainfall by District")
                ax.legend()
                plt.tight_layout()
                self.embed_figure(fig)
                return
            if re.search(r'\b(average).*rainfall\b', ql) or 'average rainfall' in ql:
                total, src = self.qasys.total_rainfall()
                if self.qasys.use_db:
                    rows = self.qasys.run_sql("SELECT AVG(total_actual) FROM rainfall_data;")
                    avg = rows[0][0]
                else:
                    avg = self.qasys.rain_df['total_actual'].dropna().mean()
                self.txt.insert(tk.END, f"Average total actual rainfall per district: {avg:.2f} mm\n(source: rainfall_data)")
                return
            if 'season' in ql or 'monsoon' in ql or 'seasonal' in ql:
                rows, src = self.qasys.seasonal_distribution()
                rows_top = rows[:10]
                districts = [r[0] for r in rows_top]
                sw = [r[1] if r[1] else 0 for r in rows_top]
                ne = [r[2] if r[2] else 0 for r in rows_top]
                winter = [r[3] if r[3] else 0 for r in rows_top]
                hot = [r[4] if r[4] else 0 for r in rows_top]
                self.txt.insert(tk.END, f"Seasonal distribution (top 10 by total_actual). (source: {src})")
                fig, ax = plt.subplots(figsize=(8,5))
                x = range(len(districts))
                ax.bar(x, sw, label='SW Monsoon')
                ax.bar(x, ne, bottom=sw, label='NE Monsoon')
                bottom = [sw[i]+ne[i] for i in range(len(sw))]
                ax.bar(x, winter, bottom=bottom, label='Winter')
                bottom2 = [bottom[i]+winter[i] for i in range(len(bottom))]
                ax.bar(x, hot, bottom=bottom2, label='Hot Weather')
                ax.set_xticks(x)
                ax.set_xticklabels(districts, rotation=45, ha='right')
                ax.set_ylabel("Rainfall (mm)")
                ax.set_title("Seasonal Contribution to Total Rainfall (Top 10)")
                ax.legend()
                plt.tight_layout()
                self.embed_figure(fig)
                return
            if 'potato' in ql or 'potatoes' in ql:
                if 'highest' in ql or 'top' in ql:
                    rows, src = self.qasys.highest_potato(top_n=10)
                    self.txt.insert(tk.END, "Top districts by potato production:\n")
                    for r in rows:
                        self.txt.insert(tk.END, f"• {r[0]} — {r[1]:.2f} tonnes\n")
                    self.txt.insert(tk.END, f"(source: {src})")
                    # small bar chart
                    districts = [r[0] for r in rows]
                    vals = [r[1] for r in rows]
                    fig, ax = plt.subplots(figsize=(6,3.5))
                    ax.barh(districts[::-1], vals[::-1])
                    ax.set_title("Top Potato Production (tonnes)")
                    plt.tight_layout()
                    self.embed_figure(fig)
                    return
                else:
                    rows, src = self.qasys.potato_yield()
                    rows_top = rows[:10]
                    self.txt.insert(tk.END, "Top potato yields (tonnes/hectare):\n")
                    for r in rows_top:
                        self.txt.insert(tk.END, f"• {r[0]} — yield {r[1]:.2f} (prod {r[2]}, area {r[3]})\n")
                    self.txt.insert(tk.END, f"(source: {src})")
                    districts = [r[0] for r in rows_top]
                    yields = [r[1] if r[1] else 0 for r in rows_top]
                    fig, ax = plt.subplots(figsize=(6,3.5))
                    ax.bar(districts, yields)
                    ax.set_xticklabels(districts, rotation=45, ha='right')
                    ax.set_title("Potato Yield (top 10)")
                    plt.tight_layout()
                    self.embed_figure(fig)
                    return
            if 'vegetable' in ql or 'other' in ql or 'other vegetables' in ql:
                if 'highest' in ql or 'top' in ql:
                    rows, src = self.qasys.highest_other_veg(top_n=10)
                    self.txt.insert(tk.END, "Top districts by other-vegetable production:\n")
                    for r in rows:
                        self.txt.insert(tk.END, f"• {r[0]} — {r[1]:.2f} tonnes\n")
                    self.txt.insert(tk.END, f"(source: {src})")
                    districts = [r[0] for r in rows]
                    vals = [r[1] for r in rows]
                    fig, ax = plt.subplots(figsize=(6,3.5))
                    ax.barh(districts[::-1], vals[::-1])
                    ax.set_title("Top Other Vegetables Production")
                    plt.tight_layout()
                    self.embed_figure(fig)
                    return
            if 'total production' in ql or (('total' in ql) and ('production' in ql)):
                rows, src = self.qasys.total_production_ranking()
                self.txt.insert(tk.END, "Total production ranking (potato + other vegetables):\n")
                for r in rows:
                    self.txt.insert(tk.END, f"• {r[0]} — {r[1]:.2f}\n")
                self.txt.insert(tk.END, f"(source: {src})")
                top5 = rows[:5]
                districts = [r[0] for r in top5]
                vals = [r[1] for r in top5]
                fig, ax = plt.subplots(figsize=(5,4))
                ax.pie(vals, labels=districts, autopct='%1.1f%%', startangle=90)
                ax.set_title("Top 5 Districts: Total Production Share")
                plt.tight_layout()
                self.embed_figure(fig)
                return
            if 'production share' in ql or 'pie' in ql:
                if self.qasys.use_db:
                    rows = self.qasys.run_sql("SELECT SUM(potato_production), SUM(other_production) FROM agriculture_data;")
                    potato_total, other_total = rows[0]
                else:
                    potato_total = self.qasys.agri_df['potato_production'].dropna().sum()
                    other_total = self.qasys.agri_df['other_production'].dropna().sum()
                self.txt.insert(tk.END, f"Potato total: {potato_total:.2f} tonnes\nOther vegetables total: {other_total:.2f} tonnes\n(source: agriculture_data)")
                fig, ax = plt.subplots(figsize=(4.5,4))
                ax.pie([potato_total, other_total], labels=['Potato','Other Vegetables'], autopct='%1.1f%%', startangle=90)
                ax.set_title("Production Share (Potato vs Other Vegetables)")
                plt.tight_layout()
                self.embed_figure(fig)
                return
            self.txt.insert(tk.END, "Sorry — I couldn't map your question to a known analysis.\n"
                                   "Try examples:\n"
                                   "• Total rainfall\n• Highest rainfall\n• Show rainfall chart\n"
                                   "• Average rainfall\n• Seasonal distribution\n"
                                   "• Highest potato production\n• Potato yield analysis\n• Production share\n")
        except Exception as e:
            self.txt.insert(tk.END, f"Error while answering: {e}")
    def on_close(self):
        self.qasys.close()
        self.root.destroy()
def main():
    root = tk.Tk()
    app = QAAppUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()
if __name__ == "__main__":
    main()
