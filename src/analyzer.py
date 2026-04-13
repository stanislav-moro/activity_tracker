# src/analyzer.py
import pandas as pd
import re
from pathlib import Path
from openpyxl.styles import Font, Border, Side
from openpyxl.utils import get_column_letter
from src.config import (
    DEFAULT_LOGS_DIR, DEFAULT_REPORTS_DIR,
    CATEGORY_GROUPS, IDLE_PROCESSES,
    NON_WORK_GROUPS, LOG_INTERVAL_SEC, GAP_THRESHOLD_MIN
)

# Предкомпиляция регулярных выражений для ускорения обработки
_COMPILED_PATTERNS = {}
for group, cats in CATEGORY_GROUPS.items():
    for cat, patterns in cats.items():
        _COMPILED_PATTERNS[(group, cat)] = re.compile("|".join(patterns), re.IGNORECASE)


# === Утилиты ===
def format_timedelta(td):
    total_seconds = int(td.total_seconds())
    h, rem = divmod(total_seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def format_minutes(total_min):
    h, m = divmod(int(round(total_min)), 60)
    if h and m: return f"{h}ч {m}м"
    return f"{h}ч" if h else f"{m}м"


# === Логика ===
def get_category(row):
    proc = row['ProcessName'].lower()
    if proc in IDLE_PROCESSES:
        return "lockapp"

    text = f"{proc} {row['WindowTitle']}".lower()

    # Поиск по предкомпилированным паттернам
    for (group, cat), regex in _COMPILED_PATTERNS.items():
        if regex.search(text):
            return f"{group}: {cat}"

    return "other"


def load_logs(path):
    df = pd.read_csv(path, encoding="utf-8", sep=',', header=None,
                     names=['Timestamp', 'ProcessName', 'WindowTitle'])
    df['Timestamp'] = pd.to_datetime(df['Timestamp'], format='%Y-%m-%d %H:%M:%S', errors='coerce')
    return df.dropna(subset=['Timestamp']).sort_values('Timestamp').reset_index(drop=True)


def calc_gaps(df, threshold):
    df['gap_min'] = df['Timestamp'].diff().dt.total_seconds() / 60
    total = df['gap_min'].apply(lambda x: x if x >= threshold else 0).sum()
    mask = df['gap_min'] >= threshold
    details = list(zip(df['Timestamp'].shift(1).loc[mask], df['Timestamp'].loc[mask], df['gap_min'].loc[mask]))
    return total, details


def build_summary(df):
    df['ACTIVITY'] = df.apply(get_category, axis=1)
    s = df.groupby('ACTIVITY').size().reset_index(name='COUNT')
    s['TOTAL TIME (minutes)'] = (s['COUNT'] * LOG_INTERVAL_SEC / 60).round(0).astype(int)
    s['TOTAL TIME'] = s['TOTAL TIME (minutes)'].apply(format_minutes)

    # Безопасное извлечение группы до двоеточия
    s['group'] = s['ACTIVITY'].apply(lambda x: x.split(':')[0] if ':' in x else x)

    total = s['TOTAL TIME (minutes)'].sum()
    s['percent'] = (s['TOTAL TIME (minutes)'] / total * 100).round(1) if total else 0
    return s.sort_values('TOTAL TIME (minutes)', ascending=False).reset_index(drop=True)


def calc_metrics(df, summary, idle_min):
    start, end = df['Timestamp'].min(), df['Timestamp'].max()
    delta_min = (end - start).total_seconds() / 60 if pd.notna(end) else 0.0
    logged_min = summary['TOTAL TIME (minutes)'].sum()

    # Время, когда ПК был включён, но активность не распознана и не является простоем
    lost_min = max(0.0, delta_min - logged_min - idle_min)

    # Исключаем отдых, блокировку и нераспознанное из рабочего времени
    exclude_groups = set(NON_WORK_GROUPS + ['other', 'lockapp'])
    work_mask = ~summary['group'].isin(exclude_groups)
    work_min = summary.loc[work_mask, 'TOTAL TIME (minutes)'].sum()

    return {
        'start': start, 'end': end, 'delta': delta_min, 'logged': logged_min,
        'idle': idle_min, 'lost': lost_min, 'work': work_min,
        'loss_pct': (lost_min / logged_min * 100) if logged_min else 0.0,
        'work_pct': (work_min / logged_min * 100) if logged_min else 0.0,
    }


def print_report(summary, metrics, mode="quick", gaps=None):
    """Выводит отчёт в консоль. Уровень детализации: quick | details | full"""

    # === 1. Группы (всегда) ===
    grp = summary.groupby('group').agg({'TOTAL TIME (minutes)': 'sum'}).reset_index()
    grp['TOTAL TIME'] = grp['TOTAL TIME (minutes)'].apply(format_minutes)
    total_grp = grp['TOTAL TIME (minutes)'].sum()
    grp['percent'] = (grp['TOTAL TIME (minutes)'] / total_grp * 100).round(1) if total_grp else 0
    grp = grp.sort_values('TOTAL TIME (minutes)', ascending=False).reset_index(drop=True)

    grp_display = grp[['group', 'TOTAL TIME', 'percent']].copy()
    grp_display['percent'] = grp_display['percent'].apply(lambda x: f"{x}%")
    grp_display.columns = ['Группа', 'Время', 'Доля']

    # === 2. Категории (для details и full) ===
    cat_display = None
    if mode in ("details", "full"):
        cat = summary.copy()
        cat = cat[['ACTIVITY', 'TOTAL TIME', 'percent']]
        cat['percent'] = cat['percent'].apply(lambda x: f"{x}%")
        cat.columns = ['Категория', 'Время', 'Доля']
        cat_display = cat

    # === 3. Выравнивание и вывод таблиц ===
    W_NAME, W_TIME, W_PERC = 20, 10, 10

    g = grp_display.copy()
    g['Группа'] = g['Группа'].str.rjust(W_NAME)
    g['Время'] = g['Время'].str.rjust(W_TIME)
    g['Доля'] = g['Доля'].str.rjust(W_PERC)
    g.columns = ['Группа'.rjust(W_NAME), 'Время'.rjust(W_TIME), 'Доля'.rjust(W_PERC)]

    print(f"\nГруппы активностей:")
    print(g.to_string(index=False, col_space=0))

    if cat_display is not None:
        c = cat_display.copy()
        c['Категория'] = c['Категория'].str.rjust(W_NAME)
        c['Время'] = c['Время'].str.rjust(W_TIME)
        c['Доля'] = c['Доля'].str.rjust(W_PERC)
        c.columns = ['Категория'.rjust(W_NAME), 'Время'.rjust(W_TIME), 'Доля'.rjust(W_PERC)]

        print(f"\nДетальные категории:")
        print(c.to_string(index=False, col_space=0))

    # === 4. Summary (всегда) ===
    print(f"\nОсновные метрики:")
    print(f"{'Начало сессии':>20}  {metrics['start'].strftime('%H:%M:%S'):>9}")
    print(f"{'Конец сессии':>20}  {metrics['end'].strftime('%H:%M:%S'):>9}")
    print(f"{'Delta':>20}  {format_minutes(metrics['delta']):>9}")
    print(f"{'ПК активен (мин)':>20}  {format_minutes(metrics['logged']):>9}")
    print(f"{'ПК неактивен (мин)':>20}  {format_minutes(metrics['idle']):>9}")
    print(f"{'% потерь (от акт-го)':>20}  {metrics['loss_pct']:>8.1f}%")
    print(f"{'% работы (от акт-го)':>20}  {metrics['work_pct']:>8.2f}%")
    print()

    # === 5. Простои (только для full) ===
    if mode == "full" and gaps:
        print(f"Время простоя:")
        for i, (b, a, d) in enumerate(gaps, 1):
            label = f"{i}."
            print(f"{label:>7}  {b.strftime('%H:%M')}  ->  {a.strftime('%H:%M')}  ({format_minutes(d)})")
        print()


def export_excel(summary, metrics, date, project_root, gaps):
    """
    Экспортирует отчёт в Excel с четырьмя листами: Categories, Groups, Summary, Gaps.
    """
    reports_dir = Path(project_root) / "reports"
    try:
        reports_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"Не удалось создать папку reports: {e}")
        return

    output_path = reports_dir / f"{date}_summary.xlsx"

    cat_df = summary.copy()
    cat_df['ACTIVITY'] = cat_df['ACTIVITY'].str.split(':', expand=True)[1].fillna('unknown')
    cat_df = cat_df[['ACTIVITY', 'COUNT', 'TOTAL TIME (minutes)', 'TOTAL TIME', 'percent']]

    grp_df = summary.groupby('group').agg({
        'COUNT': 'sum',
        'TOTAL TIME (minutes)': 'sum'
    }).reset_index()
    grp_df = grp_df.rename(columns={'group': 'ACTIVITY'})
    grp_df['TOTAL TIME'] = grp_df['TOTAL TIME (minutes)'].apply(format_minutes)
    total_grp = grp_df['TOTAL TIME (minutes)'].sum()
    grp_df['percent'] = (grp_df['TOTAL TIME (minutes)'] / total_grp * 100).round(1) if total_grp else 0
    grp_df = grp_df[['ACTIVITY', 'COUNT', 'TOTAL TIME (minutes)', 'TOTAL TIME', 'percent']]
    grp_df = grp_df.sort_values('TOTAL TIME (minutes)', ascending=False).reset_index(drop=True)

    gaps_data = []
    if gaps:
        for i, (before, after, dur) in enumerate(gaps, 1):
            t_start = before.strftime('%H:%M:%S') if pd.notna(before) else '-'
            t_end = after.strftime('%H:%M:%S') if pd.notna(after) else '-'
            h, m = divmod(int(round(dur)), 60)
            dur_str = f"{h}ч {m}м" if h else f"{m}м"
            gaps_data.append([i, t_start, t_end, dur_str])

    gaps_df = pd.DataFrame(gaps_data,
                           columns=['#', 'Начало простоя', 'Конец простоя', 'Длительность'])

    gap_durations = [dur for _, _, dur in gaps]
    gap_stats = [
        [],
        ['Кол-во простоев', len(gap_durations)],
        ['Полное время простоя (мин)', round(sum(gap_durations), 1)],
        ['Средняя длительность (мин)', round(sum(gap_durations) / len(gap_durations), 1) if gap_durations else 0.0],
        ['Макс. длительность (мин)', round(max(gap_durations), 1) if gap_durations else 0.0]
    ]

    sum_data = [
        ['Начало', metrics['start'].strftime('%H:%M:%S')],
        ['Конец', metrics['end'].strftime('%H:%M:%S')],
        ['Delta (мин)', int(round(metrics['delta']))],
        ['ПК активен (мин)', int(round(metrics['logged']))],
        ['ПК неактивен (мин)', round(metrics['idle'], 1)],
        ['% потерь (от акт-го)', round(metrics['loss_pct'], 1)],
        ['% работы (от акт-го)', round(metrics['work_pct'], 2)],
    ] + gap_stats

    sum_df = pd.DataFrame(sum_data, columns=['Metric', 'Value'])

    try:
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            cat_df.to_excel(writer, sheet_name='Categories', index=False, startrow=0)
            grp_df.to_excel(writer, sheet_name='Groups', index=False, startrow=0)
            sum_df.to_excel(writer, sheet_name='Summary', index=False, startrow=0)
            gaps_df.to_excel(writer, sheet_name='Gaps', index=False, startrow=0)

            wb = writer.book

            def bold_headers(sheet_name, num_cols):
                ws = wb[sheet_name]
                header_font = Font(bold=True)
                for col_idx in range(1, num_cols + 1):
                    cell = ws.cell(row=1, column=col_idx)
                    cell.font = header_font
                    cell.border = Border(left=Side(style=None), right=Side(style=None),
                                         top=Side(style=None), bottom=Side(style=None))

            bold_headers('Categories', 5)
            bold_headers('Groups', 5)
            bold_headers('Summary', 2)
            bold_headers('Gaps', 4)

            for sheet_name in ['Categories', 'Groups', 'Summary', 'Gaps']:
                ws = wb[sheet_name]
                for column in ws.columns:
                    col_letter = column[0].column_letter
                    max_length = max(
                        (len(str(cell.value)) for cell in column if cell.value is not None and pd.notna(cell.value)),
                        default=10
                    )
                    ws.column_dimensions[col_letter].width = min(max_length + 2, 25)

        print(f"Отчёт сохранён: {output_path}")
    except PermissionError:
        print(f"Ошибка доступа: Файл '{output_path.name}' открыт в другой программе (например, в Excel).")
        print("Закрой файл и запусти команду снова, или сохрани отчёт под другим именем.")
    except Exception as e:
        print(f"Не удалось сохранить отчёт: {e}")


# === Точка входа модуля ===
def run_analysis(date_str, mode="quick", export=False):
    """Главная функция оркестрации."""
    project_root = Path(__file__).parent.parent
    path = Path(DEFAULT_LOGS_DIR) / date_str / "usage_log.csv"
    if not path.exists():
        print(f"Нет лога: {path}")
        return

    print(f"{date_str}...")
    df = load_logs(path)
    idle_min, gaps = calc_gaps(df, GAP_THRESHOLD_MIN)
    summary = build_summary(df)
    metrics = calc_metrics(df, summary, idle_min)

    print_report(summary, metrics, mode, gaps)

    if export:
        export_excel(summary, metrics, date_str, project_root, gaps)