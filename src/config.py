# src/config.py

DEFAULT_LOGS_DIR = r"D:\app_time_usage_logs"
DEFAULT_REPORTS_DIR = r"D:\Python\activity_tracker\reports"

LOG_INTERVAL_SEC = 10
GAP_THRESHOLD_MIN = 1.0


CATEGORY_GROUPS = {
    'coding': {
        'pycharm':          [r'pycharm', r'\.py'],
        'google colab':     [r'\.ipynb', r'colab'],
    },
    'ai': {
        'qwen':             [r'qwen'],
        'deepseek':         [r'deepseek'],
    },
    'docs': {
        'google docs':      [r'google документы'],
        'word':             [r'word', r'\.doc', r'\.docx'],
        'presentation':     [r'\.pptx'],
        'pdf':              [r'\.pdf'],
        'excel':            [r'excel', r'\.xlsx', r'\.xls', r'\.csv'],
        'google tables':    [r'google таблицы', r'sheets'],
    },
    'obsidian': {
        'obsidian':         [r'obsidian', r'\.md'],
    },
    'media': {
        'video':            [r'\.mp4', r'\.mkv', r'\.avi'],
    },
    'bi': {
        'tableau':          [r'tableau'],
        'datalens':         [r'yandex datalens'],
        'power bi':         [r'power bi'],
        'superset':         [r'superset'],
    },
    'email': {
        'gmail':            [r'gmail'],
        'outlook':          [r'outlook'],
    },
    'youtube': {
        'youtube':          [r'youtube', r'картинка в картинке'],
    },
    'games': {
        'portal2':          [r'portal2'],
        'minecraft':        [r'tlauncher', r'javaw'],
        'cities skylines':  [r'cities: skylines'],
    },
    'browsers': {
        'yandex':           [r'яндекс'],
    },
    'vpn': {
        'vpn': [r'vpn'],
    }
}


IDLE_PROCESSES = ['lockapp', 'logonui']
WORK_GROUPS = ['coding', 'ai', 'documents', 'bi', 'obsidian', 'media']
NON_WORK_GROUPS = ['games', 'youtube']