from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, make_response
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
import threading
from dateutil.relativedelta import relativedelta
from apscheduler.schedulers.background import BackgroundScheduler
import pandas as pd
import os
import io
import re
import uuid
import shutil
from sqlalchemy import or_, inspect as sa_inspect, text

def format_location(val):
    if not val:
        return val
    return re.sub(r'^([a-zA-Z]+)\s*(?=\d)', r'\1-', str(val))


ALLOWED_TASK_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
TASK_IMAGE_MIMETYPE_TO_EXT = {
    'image/png': 'png',
    'image/jpeg': 'jpg',
    'image/jpg': 'jpg',
    'image/gif': 'gif',
    'image/webp': 'webp',
}


def _extract_file_ext(filename):
    if not filename or '.' not in filename:
        return ''
    return filename.rsplit('.', 1)[1].lower()


def _get_task_image_ext(file_storage):
    ext = _extract_file_ext(file_storage.filename or '')
    if ext in ALLOWED_TASK_IMAGE_EXTENSIONS:
        return ext

    guessed = TASK_IMAGE_MIMETYPE_TO_EXT.get((file_storage.mimetype or '').lower(), '')
    if guessed in ALLOWED_TASK_IMAGE_EXTENSIONS:
        return guessed
    return ''


def _save_task_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None

    ext = _get_task_image_ext(file_storage)
    if not ext:
        raise ValueError('仅支持 PNG/JPG/JPEG/GIF/WEBP 图片。')

    unique_name = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"
    upload_dir = os.path.join(app.static_folder, 'uploads', 'tasks')
    os.makedirs(upload_dir, exist_ok=True)
    abs_path = os.path.join(upload_dir, unique_name)
    file_storage.save(abs_path)
    return f"uploads/tasks/{unique_name}"


def _delete_task_image(rel_path):
    if not rel_path:
        return
    try:
        static_root = os.path.normpath(app.static_folder)
        abs_path = os.path.normpath(os.path.join(static_root, rel_path))
        if not abs_path.startswith(static_root):
            return
        if os.path.isfile(abs_path):
            os.remove(abs_path)
    except Exception:
        return


def _clone_task_image(rel_path):
    if not rel_path:
        return None
    try:
        static_root = os.path.normpath(app.static_folder)
        src_path = os.path.normpath(os.path.join(static_root, rel_path))
        if not src_path.startswith(static_root):
            return None
        if not os.path.isfile(src_path):
            return None

        ext = _extract_file_ext(src_path)
        if ext not in ALLOWED_TASK_IMAGE_EXTENSIONS:
            ext = 'jpg'

        unique_name = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"
        upload_dir = os.path.join(app.static_folder, 'uploads', 'tasks')
        os.makedirs(upload_dir, exist_ok=True)
        dst_path = os.path.join(upload_dir, unique_name)
        shutil.copy2(src_path, dst_path)
        return f"uploads/tasks/{unique_name}"
    except Exception:
        return None


def _ensure_schema_compatibility():
    inspector = sa_inspect(db.engine)
    tables = set(inspector.get_table_names())
    if 'user' in tables:
        user_cols = {c['name'] for c in inspector.get_columns('user')}
        if 'is_admin' not in user_cols:
            db.session.execute(text('ALTER TABLE user ADD COLUMN is_admin BOOLEAN DEFAULT 0'))
            db.session.commit()
    if 'special_task' in tables:
        cols = {c['name'] for c in inspector.get_columns('special_task')}
        if 'task_image_path' not in cols:
            db.session.execute(text('ALTER TABLE special_task ADD COLUMN task_image_path VARCHAR(255)'))
            db.session.commit()
        if 'task_type' not in cols:
            db.session.execute(text("ALTER TABLE special_task ADD COLUMN task_type VARCHAR(30) DEFAULT 'custom'"))
            db.session.commit()
        if 'replace_mode' not in cols:
            db.session.execute(text('ALTER TABLE special_task ADD COLUMN replace_mode VARCHAR(30)'))
            db.session.commit()
        if 'period_cycle' not in cols:
            db.session.execute(text('ALTER TABLE special_task ADD COLUMN period_cycle VARCHAR(20)'))
            db.session.commit()
    if 'task_assignment' in tables:
        task_cols = {c['name'] for c in inspector.get_columns('task_assignment')}
        if 'cycle_key' not in task_cols:
            db.session.execute(text('ALTER TABLE task_assignment ADD COLUMN cycle_key VARCHAR(40)'))
            db.session.commit()
        if 'cycle_start' not in task_cols:
            db.session.execute(text('ALTER TABLE task_assignment ADD COLUMN cycle_start DATE'))
            db.session.commit()
        if 'cycle_end' not in task_cols:
            db.session.execute(text('ALTER TABLE task_assignment ADD COLUMN cycle_end DATE'))
            db.session.commit()
    if 'email_push_rule' in tables:
        email_cols = {c['name'] for c in inspector.get_columns('email_push_rule')}
        if 'cylinder_ids_text' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN cylinder_ids_text TEXT'))
            db.session.commit()
        if 'owner_user_id' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN owner_user_id INTEGER'))
            db.session.commit()
        if 'schedule_type' not in email_cols:
            db.session.execute(text("ALTER TABLE email_push_rule ADD COLUMN schedule_type VARCHAR(20) DEFAULT 'daily'"))
            db.session.commit()
        if 'schedule_time' not in email_cols:
            db.session.execute(text("ALTER TABLE email_push_rule ADD COLUMN schedule_time VARCHAR(5) DEFAULT '08:00'"))
            db.session.commit()
        if 'schedule_weekday' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN schedule_weekday INTEGER DEFAULT 0'))
            db.session.commit()
        if 'schedule_once_at' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN schedule_once_at VARCHAR(16)'))
            db.session.commit()
        if 'condition_new_cycle' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition_new_cycle BOOLEAN DEFAULT 1'))
            db.session.commit()
        if 'condition_near_overdue' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition_near_overdue BOOLEAN DEFAULT 1'))
            db.session.commit()
        if 'trigger_mode' not in email_cols:
            db.session.execute(text("ALTER TABLE email_push_rule ADD COLUMN trigger_mode VARCHAR(20) DEFAULT 'periodic'"))
            db.session.commit()
        if 'condition1_type' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition1_type VARCHAR(40)'))
            db.session.commit()
        if 'condition1_value' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition1_value FLOAT'))
            db.session.commit()
        if 'logic_12' not in email_cols:
            db.session.execute(text("ALTER TABLE email_push_rule ADD COLUMN logic_12 VARCHAR(10) DEFAULT 'and'"))
            db.session.commit()
        if 'condition2_type' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition2_type VARCHAR(40)'))
            db.session.commit()
        if 'condition2_value' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition2_value FLOAT'))
            db.session.commit()
        if 'logic_23' not in email_cols:
            db.session.execute(text("ALTER TABLE email_push_rule ADD COLUMN logic_23 VARCHAR(10) DEFAULT 'and'"))
            db.session.commit()
        if 'condition3_type' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition3_type VARCHAR(40)'))
            db.session.commit()
        if 'condition3_value' not in email_cols:
            db.session.execute(text('ALTER TABLE email_push_rule ADD COLUMN condition3_value FLOAT'))
            db.session.commit()


from config import Config
from models import db, User, Cylinder, InspectRecord, ReplacementRecord, EmailPushRule, EmailPushRecord, SpecialTask, TaskRecordField, TaskAssignment, TaskValue, ChangePoint, TaskGuide
from mailer import check_overdue_tasks

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
scheduler = None

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def calc_next_date(last_date, frequency):
    if not last_date: return None
    if frequency == 'day': return last_date + timedelta(days=1)
    elif frequency == 'week': return last_date + timedelta(weeks=1)
    elif frequency == 'biweek': return last_date + timedelta(weeks=2)
    elif frequency == 'month': return last_date + relativedelta(months=1)
    elif frequency == 'quarter': return last_date + relativedelta(months=3)
    return last_date + timedelta(weeks=1)


CHANGE_TYPE_LABELS = {
    'inspect': '巡检',
    'replace': '更换',
    'repair': '维修',
    'edit': '台账修改',
    'task': '任务记录',
    'manual': '手动记录'
}

CHANGE_TYPE_COLORS = {
    'inspect': '#3b82f6',
    'replace': '#f59e0b',
    'repair': '#ef4444',
    'edit': '#8b5cf6',
    'task': '#10b981',
    'manual': '#06b6d4'
}


TASK_TYPE_LABELS = {
    'shake_check': '晃动量检查',
    'replacement': '更换类任务',
    'custom': '其他自定义'
}

TASK_REPLACE_MODE_LABELS = {
    'whole': '更换整机',
    'part': '更换部件'
}

TASK_PERIOD_LABELS = {
    'day': '天',
    'week': '周',
    'biweek': '双周',
    'month': '月',
    'quarter': '3月',
    'halfyear': '半年'
}

EMAIL_CONDITION_LABELS = {
    'max_shake_ge': '最大晃动量 >= 阈值',
    'risky_count_ge': '超阈值气缸数量 >= 阈值',
    'overdue_count_ge': '逾期气缸数量 >= 阈值'
}

EMAIL_LOGIC_LABELS = {
    'and': '且 (AND)',
    'or': '或 (OR)'
}

EMAIL_TRIGGER_MODE_LABELS = {
    'periodic': '按固定周期',
    'immediate': '条件满足立即触发'
}

SHAKE_BUCKETS = [
    {
        'key': 'zero',
        'label': '0mm',
        'period_label': '3个月检查一次',
        'frequency': 'quarter',
        'color': '#2563eb'
    },
    {
        'key': 'low',
        'label': '0-2mm',
        'period_label': '1个月检查一次',
        'frequency': 'month',
        'color': '#f59e0b'
    },
    {
        'key': 'mid',
        'label': '2-5mm',
        'period_label': '2周检查一次',
        'frequency': 'biweek',
        'color': '#dc2626'
    },
    {
        'key': 'high',
        'label': '>=5mm',
        'period_label': '1周检查一次',
        'frequency': 'week',
        'color': '#7c3aed'
    }
]

SHAKE_BUCKET_MAP = {item['key']: item for item in SHAKE_BUCKETS}


def _shake_bucket_key(max_shake):
    shake = _round_one(max_shake)
    if shake is None:
        shake = 0.0
    if abs(shake) < 0.05:
        return 'zero'
    if shake < 2:
        return 'low'
    if shake < 5:
        return 'mid'
    return 'high'


def _cycle_window_by_frequency(frequency, today_val, anchor_date=None):
    if frequency == 'week':
        start_day = today_val - timedelta(days=today_val.weekday())
        end_day = start_day + timedelta(days=6)
        return start_day, end_day

    if frequency == 'biweek':
        base_day = anchor_date or today_val
        anchor = base_day - timedelta(days=base_day.weekday())
        delta_days = (today_val - anchor).days
        cycle_index = delta_days // 14
        start_day = anchor + timedelta(days=cycle_index * 14)
        end_day = start_day + timedelta(days=13)
        return start_day, end_day

    if frequency == 'month':
        start_day = today_val.replace(day=1)
        end_day = (start_day + relativedelta(months=1)) - timedelta(days=1)
        return start_day, end_day

    if frequency == 'quarter':
        quarter_month = ((today_val.month - 1) // 3) * 3 + 1
        start_day = date(today_val.year, quarter_month, 1)
        end_day = (start_day + relativedelta(months=3)) - timedelta(days=1)
        return start_day, end_day

    return today_val, today_val


def _compact_location_text(location_text):
    raw = (location_text or '').strip()
    if not raw:
        return ''
    return raw.replace('-', '').replace(' ', '')


def _simple_cylinder_name(cyl):
    if cyl is None:
        return '-'

    area_text = (getattr(cyl, 'area', None) or getattr(cyl, 'team', None) or '').strip()
    location_text = _compact_location_text(getattr(cyl, 'location', None) or '')
    if area_text and location_text:
        return f"{area_text}-{location_text}"

    code_text = (getattr(cyl, 'cylinder_code', None) or '').strip()
    if code_text:
        parts = [p.strip() for p in code_text.split('-') if p.strip()]
        if len(parts) >= 3:
            return f"{parts[0]}-{_compact_location_text(parts[2])}"
        return code_text

    return '-'


def _normalize_task_type(raw_type):
    task_type = (raw_type or '').strip().lower()
    if task_type not in TASK_TYPE_LABELS:
        return 'custom'
    return task_type


def _normalize_replace_mode(raw_mode):
    replace_mode = (raw_mode or '').strip().lower()
    if replace_mode not in TASK_REPLACE_MODE_LABELS:
        return None
    return replace_mode


def _normalize_task_period(raw_period):
    period = (raw_period or '').strip().lower()
    if period not in TASK_PERIOD_LABELS:
        return None
    return period


def _build_fixed_task_fields(task_type):
    if task_type == 'shake_check':
        return [
            ('f1', '打开位晃动量', 'number', True, 1),
            ('f2', '夹紧位晃动量', 'number', True, 2)
        ]
    if task_type == 'replacement':
        return [
            ('f1', '打开位晃动量', 'number', False, 1),
            ('f2', '夹紧位晃动量', 'number', False, 2),
            ('f3', '更换执行说明', 'text', False, 3)
        ]
    return []


def _get_task_cycle_meta(task, ref_day=None):
    period = _normalize_task_period(getattr(task, 'period_cycle', None))
    if not period:
        return None

    today = ref_day or date.today()
    created_at = getattr(task, 'created_at', None)
    if isinstance(created_at, datetime):
        base_day = created_at.date()
    elif isinstance(created_at, date):
        base_day = created_at
    else:
        base_day = today

    if period == 'day':
        start_day = today
        end_day = today
        cycle_key = today.strftime('%Y%m%d')
    elif period == 'week':
        start_day = today - timedelta(days=today.weekday())
        end_day = start_day + timedelta(days=6)
        cycle_key = start_day.strftime('%Y%m%d')
    elif period == 'biweek':
        anchor = base_day - timedelta(days=base_day.weekday())
        delta_days = (today - anchor).days
        cycle_index = delta_days // 14
        start_day = anchor + timedelta(days=cycle_index * 14)
        end_day = start_day + timedelta(days=13)
        cycle_key = start_day.strftime('%Y%m%d')
    elif period == 'month':
        start_day = today.replace(day=1)
        end_day = (start_day + relativedelta(months=1)) - timedelta(days=1)
        cycle_key = start_day.strftime('%Y%m')
    elif period == 'quarter':
        quarter_month = ((today.month - 1) // 3) * 3 + 1
        start_day = date(today.year, quarter_month, 1)
        end_day = (start_day + relativedelta(months=3)) - timedelta(days=1)
        cycle_key = f"{today.year}Q{((today.month - 1) // 3) + 1}"
    else:  # halfyear
        if today.month <= 6:
            start_day = date(today.year, 1, 1)
            end_day = date(today.year, 6, 30)
            cycle_key = f"{today.year}H1"
        else:
            start_day = date(today.year, 7, 1)
            end_day = date(today.year, 12, 31)
            cycle_key = f"{today.year}H2"

    return {
        'key': cycle_key,
        'start': start_day,
        'end': end_day
    }


def _format_task_cycle_display(task):
    meta = _get_task_cycle_meta(task)
    if not meta:
        return '一次性任务'
    if meta['start'] == meta['end']:
        return f"当前周期：{meta['start'].strftime('%Y-%m-%d')}"
    return f"当前周期：{meta['start'].strftime('%Y-%m-%d')} ~ {meta['end'].strftime('%Y-%m-%d')}"


def _rollover_task_assignments_if_needed(task, assignments):
    meta = _get_task_cycle_meta(task)
    if meta is None:
        return False

    changed = False
    for assignment in assignments:
        if (assignment.cycle_key or '') == meta['key'] and assignment.cycle_start == meta['start'] and assignment.cycle_end == meta['end']:
            continue

        for item in list(assignment.values):
            db.session.delete(item)

        assignment.progress_status = '待实施'
        assignment.remarks = None
        assignment.cycle_key = meta['key']
        assignment.cycle_start = meta['start']
        assignment.cycle_end = meta['end']
        assignment.updated_by = '系统'
        changed = True

    return changed


def _to_datetime(val):
    if isinstance(val, datetime):
        return val
    if isinstance(val, date):
        return datetime.combine(val, datetime.min.time())
    return datetime.now()


def _round_one(value):
    if value is None:
        return None
    try:
        return round(float(value), 1)
    except (TypeError, ValueError):
        return None


def _parse_numeric_value(raw_text):
    if raw_text is None:
        return None
    text_val = str(raw_text).strip()
    if not text_val:
        return None
    match = re.search(r'-?\d+(?:\.\d+)?', text_val)
    if not match:
        return None
    try:
        return round(float(match.group(0)), 1)
    except (TypeError, ValueError):
        return None


def _normalize_metric_name(field_label, field_key=''):
    label = (field_label or '').strip()
    key = (field_key or '').strip()
    if '夹紧' in label and '晃动' in label:
        return '夹紧位晃动量'
    if '打开' in label and '晃动' in label:
        return '打开位晃动量'
    if label:
        return label
    return key or '数值'


def _upsert_change_point(
    *,
    event_key,
    cylinder_id,
    event_time,
    event_type,
    metric_name,
    value_numeric,
    description,
    operator,
    source_type,
    source_ref
):
    row = ChangePoint.query.filter_by(event_key=event_key).first() if event_key else None
    if row is None:
        row = ChangePoint(event_key=event_key)
        db.session.add(row)

    row.cylinder_id = cylinder_id
    row.event_time = _to_datetime(event_time)
    row.event_type = event_type or 'manual'
    row.metric_name = (metric_name or '').strip() or None
    row.value_numeric = _round_one(value_numeric)
    row.description = (description or '').strip() or None
    row.operator = (operator or '').strip() or None
    row.source_type = (source_type or '').strip() or None
    row.source_ref = str(source_ref).strip() if source_ref is not None else None
    return row


def _create_change_point(
    *,
    cylinder_id,
    event_type,
    metric_name=None,
    value_numeric=None,
    description='',
    operator='',
    source_type=None,
    source_ref=None,
    event_time=None,
    event_key=None
):
    return _upsert_change_point(
        event_key=event_key,
        cylinder_id=cylinder_id,
        event_time=event_time or datetime.now(),
        event_type=event_type,
        metric_name=metric_name,
        value_numeric=value_numeric,
        description=description,
        operator=operator,
        source_type=source_type,
        source_ref=source_ref
    )


def _sync_inspect_change_points(record):
    if not record:
        return

    operator = record.inspector or '系统'
    notes_text = (record.notes or '').strip()
    clamp_val = _round_one(record.clamp_shake)
    open_val = _round_one(record.open_shake)
    if clamp_val is None:
        clamp_val = 0.0
    if open_val is None:
        open_val = 0.0
    _upsert_change_point(
        event_key=f'inspect:{record.id}:clamp',
        cylinder_id=record.cylinder_id,
        event_time=record.inspect_date,
        event_type='inspect',
        metric_name='夹紧位晃动量',
        value_numeric=record.clamp_shake,
        description=f"巡检记录：夹紧位晃动量 {clamp_val:.1f}mm" + (f"；{notes_text}" if notes_text else ''),
        operator=operator,
        source_type='inspect',
        source_ref=record.id
    )
    _upsert_change_point(
        event_key=f'inspect:{record.id}:open',
        cylinder_id=record.cylinder_id,
        event_time=record.inspect_date,
        event_type='inspect',
        metric_name='打开位晃动量',
        value_numeric=record.open_shake,
        description=f"巡检记录：打开位晃动量 {open_val:.1f}mm" + (f"；{notes_text}" if notes_text else ''),
        operator=operator,
        source_type='inspect',
        source_ref=record.id
    )


def _sync_replace_change_points(record):
    if not record:
        return

    operator = record.replacer or '系统'
    reason_text = (record.reason or '').strip()
    clamp_val = _round_one(record.clamp_shake)
    open_val = _round_one(record.open_shake)
    if clamp_val is None:
        clamp_val = 0.0
    if open_val is None:
        open_val = 0.0
    _upsert_change_point(
        event_key=f'replace:{record.id}:info',
        cylinder_id=record.cylinder_id,
        event_time=record.replace_date,
        event_type='replace',
        metric_name=None,
        value_numeric=None,
        description='更换气缸' + (f"：{reason_text}" if reason_text else ''),
        operator=operator,
        source_type='replace',
        source_ref=record.id
    )
    _upsert_change_point(
        event_key=f'replace:{record.id}:clamp',
        cylinder_id=record.cylinder_id,
        event_time=record.replace_date,
        event_type='replace',
        metric_name='夹紧位晃动量',
        value_numeric=record.clamp_shake,
        description=f"更换后初始值：夹紧位晃动量 {clamp_val:.1f}mm",
        operator=operator,
        source_type='replace',
        source_ref=record.id
    )
    _upsert_change_point(
        event_key=f'replace:{record.id}:open',
        cylinder_id=record.cylinder_id,
        event_time=record.replace_date,
        event_type='replace',
        metric_name='打开位晃动量',
        value_numeric=record.open_shake,
        description=f"更换后初始值：打开位晃动量 {open_val:.1f}mm",
        operator=operator,
        source_type='replace',
        source_ref=record.id
    )


def _sync_legacy_change_points(cylinder_id=None):
    inspect_query = InspectRecord.query
    replace_query = ReplacementRecord.query
    if cylinder_id:
        inspect_query = inspect_query.filter_by(cylinder_id=cylinder_id)
        replace_query = replace_query.filter_by(cylinder_id=cylinder_id)

    for record in inspect_query.all():
        _sync_inspect_change_points(record)
    for record in replace_query.all():
        _sync_replace_change_points(record)


def _latest_metric_value(cylinder_id, metric_name):
    latest = ChangePoint.query.filter_by(cylinder_id=cylinder_id, metric_name=metric_name)\
        .filter(ChangePoint.value_numeric.isnot(None))\
        .order_by(ChangePoint.event_time.desc(), ChangePoint.id.desc())\
        .first()
    if latest is None:
        return None
    return _round_one(latest.value_numeric)


def _build_edit_change_desc(old_value, new_value, label):
    old_text = (old_value or '').strip() if isinstance(old_value, str) else (str(old_value) if old_value is not None else '')
    new_text = (new_value or '').strip() if isinstance(new_value, str) else (str(new_value) if new_value is not None else '')
    if old_text == new_text:
        return ''
    return f"{label}: {old_text or '-'} -> {new_text or '-'}"

@app.route('/')
@login_required
def index():
    # 1. 基础数据统计
    total_cyls = Cylinder.query.count()
    today = date.today()
    overdue_count = Cylinder.query.filter(Cylinder.next_inspect_date < today).count()
    
    # 2. 最新高晃动风险 Top 5 (依据最近一次巡检记录)
    # 取出所有气缸及其最新巡检记录
    cylinders = Cylinder.query.all()
    risk_list = []
    shake_dist = {'0mm': 0, '0-2mm': 0, '2-5mm': 0, '>5mm': 0}
    
    for c in cylinders:
        last_record = InspectRecord.query.filter_by(cylinder_id=c.id).order_by(InspectRecord.inspect_date.desc()).first()
        if last_record:
            max_shake = max(last_record.clamp_shake, last_record.open_shake)
            
            # 分级统计
            if max_shake == 0:
                shake_dist['0mm'] += 1
            elif 0 < max_shake <= 2:
                shake_dist['0-2mm'] += 1
            elif 2 < max_shake <= 5:
                shake_dist['2-5mm'] += 1
            else:
                shake_dist['>5mm'] += 1

            if max_shake > 0:
                risk_list.append({
                    'code': c.cylinder_code,
                    'location': c.location,
                    'max_shake': max_shake,
                    'threshold': c.alert_threshold,
                    'date': last_record.inspect_date.strftime('%Y-%m-%d')
                })
    # 按最大晃动量从高到低排序，取前5名
    risk_list.sort(key=lambda x: x['max_shake'], reverse=True)
    top_risks = risk_list[:5]

    # 3. 更换记录统计（首页KPI）
    replacements = ReplacementRecord.query.all()
    recent_30d_start = datetime.combine(today - timedelta(days=30), datetime.min.time())
    replacements_30d = ReplacementRecord.query.filter(ReplacementRecord.replace_date >= recent_30d_start).count()

    # 4. 基础台账维度统计（区域/所属设备/品牌）
    area_counter = {}
    equipment_counter = {}
    brand_counter = {}
    for c in cylinders:
        area_name = (c.area or c.team or '未填写').strip() if (c.area or c.team) else '未填写'
        equip_name = (c.equipment or '未填写').strip() if c.equipment else '未填写'
        brand_name = (c.brand or '未填写').strip() if c.brand else '未填写'
        area_counter[area_name] = area_counter.get(area_name, 0) + 1
        equipment_counter[equip_name] = equipment_counter.get(equip_name, 0) + 1
        brand_counter[brand_name] = brand_counter.get(brand_name, 0) + 1

    area_items = sorted(area_counter.items(), key=lambda x: x[1], reverse=True)
    equipment_items = sorted(equipment_counter.items(), key=lambda x: x[1], reverse=True)
    brand_items = sorted(brand_counter.items(), key=lambda x: x[1], reverse=True)

    area_keys = [k for k, _ in area_items]
    area_values = [v for _, v in area_items]
    equipment_keys = [k for k, _ in equipment_items]
    equipment_values = [v for _, v in equipment_items]
    brand_keys = [k for k, _ in brand_items]
    brand_values = [v for _, v in brand_items]

    # 5. 任务总览统计
    active_tasks = SpecialTask.query.filter_by(is_active=True).order_by(SpecialTask.created_at.desc()).all()
    task_total = len(active_tasks)
    task_completed = 0
    task_in_progress = 0
    task_overdue = 0

    assignment_total = 0
    assignment_completed = 0
    assignment_pending = 0
    assignment_overdue = 0
    assignment_canceled = 0
    recent_task_overview = []

    for t in active_tasks:
        rows = t.assignments or []
        total_cnt = len(rows)
        done_cnt = 0

        for a in rows:
            status = (a.progress_status or '待实施').strip()
            if t.due_date and t.due_date < today and status not in ('完成', '取消'):
                status = '逾期'

            assignment_total += 1
            if status == '完成':
                assignment_completed += 1
                done_cnt += 1
            elif status == '逾期':
                assignment_overdue += 1
            elif status == '取消':
                assignment_canceled += 1
            else:
                assignment_pending += 1

        if total_cnt > 0 and done_cnt == total_cnt:
            task_state = '已完成'
            task_completed += 1
        elif t.due_date and t.due_date < today and done_cnt < total_cnt:
            task_state = '逾期'
            task_overdue += 1
        else:
            task_state = '进行中'
            task_in_progress += 1

        if len(recent_task_overview) < 6:
            recent_task_overview.append({
                'title': t.title,
                'due_date': t.due_date.strftime('%Y-%m-%d') if t.due_date else '-',
                'done_count': done_cnt,
                'total_count': total_cnt,
                'state': task_state
            })

    task_completion_rate = round((assignment_completed / assignment_total) * 100, 1) if assignment_total else 0
    task_overdue_rate = round((assignment_overdue / assignment_total) * 100, 1) if assignment_total else 0

    # 6. 晃动量任务总览（按四档展示当前周期完成率与执行次数）
    shake_cycle_stats = {
        item['key']: {
            'key': item['key'],
            'label': item['label'],
            'period_label': item['period_label'],
            'total': 0,
            'done': 0,
            'completion_rate': 0.0,
        }
        for item in SHAKE_BUCKETS
    }

    for c in cylinders:
        first_record = InspectRecord.query.filter_by(cylinder_id=c.id).order_by(InspectRecord.inspect_date.asc(), InspectRecord.id.asc()).first()
        if first_record is None:
            continue

        latest_record = InspectRecord.query.filter_by(cylinder_id=c.id)\
            .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
            .first()
        if latest_record is None:
            continue

        latest_max = max(latest_record.clamp_shake or 0.0, latest_record.open_shake or 0.0)
        bucket_key = _shake_bucket_key(latest_max)
        bucket_info = SHAKE_BUCKET_MAP[bucket_key]

        cycle_start, cycle_end = _cycle_window_by_frequency(
            bucket_info['frequency'],
            today,
            anchor_date=first_record.inspect_date.date() if isinstance(first_record.inspect_date, datetime) else today
        )
        cycle_start_dt = datetime.combine(cycle_start, datetime.min.time())
        cycle_end_dt = datetime.combine(cycle_end, datetime.max.time())
        cycle_record = InspectRecord.query.filter_by(cylinder_id=c.id)\
            .filter(InspectRecord.inspect_date >= cycle_start_dt)\
            .filter(InspectRecord.inspect_date <= cycle_end_dt)\
            .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
            .first()

        bucket_stat = shake_cycle_stats[bucket_key]
        bucket_stat['total'] += 1
        if cycle_record is not None:
            bucket_stat['done'] += 1

    shake_cycle_overview = []
    for item in SHAKE_BUCKETS:
        row = shake_cycle_stats[item['key']]
        row['completion_rate'] = round((row['done'] / row['total']) * 100, 1) if row['total'] else 0.0
        shake_cycle_overview.append(row)

    inspected_cyls = shake_dist['0mm'] + shake_dist['0-2mm'] + shake_dist['2-5mm'] + shake_dist['>5mm']
    uninspected_cyls = max(0, total_cyls - inspected_cyls)
    inspect_coverage = round((inspected_cyls / total_cyls) * 100, 1) if total_cyls else 0
    overdue_rate = round((overdue_count / total_cyls) * 100, 1) if total_cyls else 0
    high_risk_count = shake_dist['>5mm']
    medium_risk_count = shake_dist['2-5mm']

    return render_template('index.html', 
                           total_cyls=total_cyls, 
                           overdue_count=overdue_count,
                           total_replacements=len(replacements),
                           replacements_30d=replacements_30d,
                           inspected_cyls=inspected_cyls,
                           uninspected_cyls=uninspected_cyls,
                           inspect_coverage=inspect_coverage,
                           overdue_rate=overdue_rate,
                           high_risk_count=high_risk_count,
                           medium_risk_count=medium_risk_count,
                           task_total=task_total,
                           task_completed=task_completed,
                           task_in_progress=task_in_progress,
                           task_overdue=task_overdue,
                           assignment_total=assignment_total,
                           assignment_completed=assignment_completed,
                           assignment_pending=assignment_pending,
                           assignment_overdue=assignment_overdue,
                           assignment_canceled=assignment_canceled,
                           task_completion_rate=task_completion_rate,
                           task_overdue_rate=task_overdue_rate,
                           recent_task_overview=recent_task_overview,
                           shake_cycle_overview=shake_cycle_overview,
                           today_date=today.strftime('%Y-%m-%d'),
                           area_keys=area_keys,
                           area_values=area_values,
                           equipment_keys=equipment_keys,
                           equipment_values=equipment_values,
                           brand_keys=brand_keys,
                           brand_values=brand_values,
                           top_risks=top_risks,
                           shake_dist=shake_dist)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        flash('用户名或密码错误')
    return render_template('login.html')


@app.route('/healthz')
def healthz():
    try:
        db.session.execute(text('SELECT 1'))
        return jsonify({'status': 'ok'}), 200
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


def _is_management_user(user_obj=None):
    user_ref = user_obj or current_user
    if not user_ref or not getattr(user_ref, 'is_authenticated', False):
        return False
    if getattr(user_ref, 'is_admin', False):
        return True
    team_name = (getattr(user_ref, 'team', '') or '').strip()
    return team_name in ('管理组', 'ALL')


def _cylinder_scope_query():
    scoped = Cylinder.query
    if _is_management_user():
        return scoped
    team_name = (getattr(current_user, 'team', '') or '').strip()
    if not team_name:
        return scoped.filter(text('1=0'))
    return scoped.filter(or_(Cylinder.area == team_name, Cylinder.team == team_name))


def _can_access_cylinder_row(cylinder_obj):
    if cylinder_obj is None:
        return False
    if _is_management_user():
        return True
    team_name = (getattr(current_user, 'team', '') or '').strip()
    if not team_name:
        return False
    area_name = (cylinder_obj.area or '').strip()
    owner_team = (cylinder_obj.team or '').strip()
    return area_name == team_name or owner_team == team_name


def _can_record_change_for_cylinder(cylinder_obj):
    if cylinder_obj is None:
        return False
    if getattr(current_user, 'is_admin', False):
        return True

    team_name = (getattr(current_user, 'team', '') or '').strip()
    if not team_name:
        return False

    area_name = (cylinder_obj.area or '').strip()
    owner_team = (cylinder_obj.team or '').strip()
    return area_name == team_name or owner_team == team_name


def _team_options_from_areas():
    area_rows = db.session.query(Cylinder.area).filter(Cylinder.area.isnot(None)).all()
    options = sorted({(row[0] or '').strip() for row in area_rows if (row[0] or '').strip() and (row[0] or '').strip().upper() != 'ALL'})
    if '管理组' not in options:
        options.append('管理组')
    return options


def _trigger_immediate_email_checks():
    def _runner(flask_app):
        try:
            check_overdue_tasks(flask_app, mode_filter='immediate')
        except Exception:
            return

    thread = threading.Thread(target=_runner, args=(app,), daemon=True)
    thread.start()


@app.route('/account/password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = (request.form.get('current_password') or '').strip()
        new_password = (request.form.get('new_password') or '').strip()
        confirm_password = (request.form.get('confirm_password') or '').strip()

        if not check_password_hash(current_user.password, current_password):
            flash('当前密码不正确。')
            return redirect(url_for('change_password'))

        if len(new_password) < 6:
            flash('新密码至少 6 位。')
            return redirect(url_for('change_password'))

        if new_password != confirm_password:
            flash('两次输入的新密码不一致。')
            return redirect(url_for('change_password'))

        current_user.password = generate_password_hash(new_password)
        db.session.commit()
        flash('密码修改成功。')
        return redirect(url_for('index'))

    return render_template('change_password.html')


@app.route('/users', methods=['GET', 'POST'])
@login_required
def users():
    if not getattr(current_user, 'is_admin', False):
        flash('仅管理员可访问用户管理。')
        return redirect(url_for('index'))

    team_options = _team_options_from_areas()

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        init_password = (request.form.get('init_password') or '').strip()
        team = (request.form.get('team') or '').strip()

        if not username or not init_password or not team:
            flash('请完整填写用户名、初始密码和所属班组。')
            return redirect(url_for('users'))

        if team not in team_options:
            flash('所属班组不在可选范围内。')
            return redirect(url_for('users'))

        exists = User.query.filter_by(username=username).first()
        if exists:
            flash('用户名已存在，请更换。')
            return redirect(url_for('users'))

        new_user = User(
            username=username,
            password=generate_password_hash(init_password),
            team=team,
            is_admin=False
        )
        db.session.add(new_user)
        db.session.commit()
        flash('用户创建成功。')
        return redirect(url_for('users'))

    all_users = User.query.order_by(User.is_admin.desc(), User.username.asc()).all()
    return render_template('users.html', users=all_users, team_options=team_options)


@app.route('/users/<int:user_id>/edit', methods=['POST'])
@login_required
def edit_user(user_id):
    if not getattr(current_user, 'is_admin', False):
        flash('仅管理员可编辑用户。')
        return redirect(url_for('index'))

    target_user = User.query.get_or_404(user_id)
    team_options = _team_options_from_areas()

    username = (request.form.get('username') or '').strip()
    team = (request.form.get('team') or '').strip()
    new_password = (request.form.get('new_password') or '').strip()

    if not username or not team:
        flash('用户名和所属班组不能为空。')
        return redirect(url_for('users'))

    if team not in team_options:
        flash('所属班组不在可选范围内。')
        return redirect(url_for('users'))

    dup_user = User.query.filter(User.username == username, User.id != target_user.id).first()
    if dup_user:
        flash('用户名已存在，请更换。')
        return redirect(url_for('users'))

    target_user.username = username
    target_user.team = team
    if new_password:
        if len(new_password) < 6:
            flash('新密码至少 6 位。')
            return redirect(url_for('users'))
        target_user.password = generate_password_hash(new_password)

    db.session.commit()
    flash('用户信息已更新。')
    return redirect(url_for('users'))


@app.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    if not getattr(current_user, 'is_admin', False):
        flash('仅管理员可删除用户。')
        return redirect(url_for('index'))

    target_user = User.query.get_or_404(user_id)
    if target_user.is_admin:
        flash('管理员账号不可删除。')
        return redirect(url_for('users'))

    if target_user.id == current_user.id:
        flash('不可删除当前登录用户。')
        return redirect(url_for('users'))

    EmailPushRule.query.filter_by(owner_user_id=target_user.id).update({'owner_user_id': None}, synchronize_session=False)
    db.session.delete(target_user)
    db.session.commit()
    flash('用户已删除。')
    return redirect(url_for('users'))

def _enrich_cylinders(cyls):
    for c in cyls:
        last_rec = InspectRecord.query.filter_by(cylinder_id=c.id).order_by(InspectRecord.inspect_date.desc()).first()
        c.max_shake = max(last_rec.clamp_shake, last_rec.open_shake) if last_rec else 0.0
        c.last_inspector = last_rec.inspector if last_rec else "无"
        
        # 判定是否本期已完成 (如果未到下次检查日期，或者不存在预警，视为已完成本期)
        today = date.today()
        from datetime import timedelta
        def get_cycles(target_date, shake):
            year = target_date.year
            if shake >= 5:
                iso_year, iso_week, iso_day = target_date.isocalendar()
                start = target_date - timedelta(days=iso_day - 1)
                end = start + timedelta(days=6)
            elif 2 <= shake < 5:
                iso_year, iso_week, iso_day = target_date.isocalendar()
                cycle_week = iso_week if (iso_week % 2 != 0) else iso_week - 1
                days_to_subtract = (iso_week - cycle_week) * 7 + (iso_day - 1)
                start = target_date - timedelta(days=days_to_subtract)
                end = start + timedelta(days=13)
            else:
                month = target_date.month
                q = (month - 1) // 3
                start_month = q * 3 + 1
                start = date(year, start_month, 1)
                if start_month + 3 > 12:
                    end_month = 1
                    end_year = year + 1
                else:
                    end_month = start_month + 3
                    end_year = year
                end = date(end_year, end_month, 1) - timedelta(days=1)
            return start, end
            
        curr_start, curr_end = get_cycles(today, c.max_shake)
        prev_date = curr_start - timedelta(days=1)
        prev_start, prev_end = get_cycles(prev_date, c.max_shake)
        
        baseline_date = c.last_inspect_date or c.installation_date or today
        if hasattr(baseline_date, 'date'):
            try:
                baseline_date = baseline_date.date()
            except:
                pass
                
        if baseline_date >= curr_start:
            c.status_code = 'completed'
            c.status_days = (curr_end - today).days
            c.status_node = curr_end
        elif baseline_date < prev_start:
            c.status_code = 'overdue'
            c.status_days = max(0, (today - prev_end).days)
            c.status_node = prev_end
        else:
            c.status_code = 'pending'
            c.status_days = (curr_end - today).days
            c.status_node = curr_end
            
        c.is_completed = 'completed' if c.status_code != 'overdue' else 'overdue'

@app.route('/cylinders')
@login_required
def cylinders():
    page_text = (request.args.get('page') or '1').strip()
    page = int(page_text) if page_text.isdigit() and int(page_text) > 0 else 1
    per_page = 20

    search_keyword = (request.args.get('q') or '').strip()
    team_filter = (request.args.get('team') or '').strip()
    brand_filter = (request.args.get('brand') or '').strip()
    equip_filter = (request.args.get('equip') or '').strip()
    loc_prefix_filter = (request.args.get('loc_prefix') or '').strip()

    my_area = (getattr(current_user, 'team', '') or '').strip()
    show_my_area_filter = not _is_management_user()

    all_filter_rows = Cylinder.query.with_entities(
        Cylinder.area,
        Cylinder.team,
        Cylinder.brand,
        Cylinder.equipment,
        Cylinder.location
    ).all()

    team_options_set = set()
    brand_options_set = set()
    equip_options_set = set()
    loc_prefix_options_set = set()
    for area_val, team_val, brand_val, equip_val, loc_val in all_filter_rows:
        display_area = (area_val or team_val or '').strip()
        if display_area and display_area != '未分配':
            team_options_set.add(display_area)

        brand_text = (brand_val or '').strip()
        if brand_text and brand_text != '-':
            brand_options_set.add(brand_text)

        equip_text = (equip_val or '').strip()
        if equip_text and equip_text != '-':
            equip_options_set.add(equip_text)

        loc_text = (loc_val or '').strip()
        if loc_text and loc_text != '-':
            loc_prefix = loc_text.split('-', 1)[0].strip() if '-' in loc_text else loc_text
            if loc_prefix:
                loc_prefix_options_set.add(loc_prefix)

    scoped_query = Cylinder.query
    if search_keyword:
        like_text = f"%{search_keyword}%"
        scoped_query = scoped_query.filter(or_(
            Cylinder.cylinder_code.ilike(like_text),
            Cylinder.model_type.ilike(like_text),
            Cylinder.area.ilike(like_text),
            Cylinder.team.ilike(like_text),
            Cylinder.location.ilike(like_text),
            Cylinder.brand.ilike(like_text),
            Cylinder.equipment.ilike(like_text),
        ))

    if team_filter:
        if team_filter == '__mine__':
            if my_area:
                scoped_query = scoped_query.filter(or_(Cylinder.area == my_area, Cylinder.team == my_area))
            else:
                scoped_query = scoped_query.filter(Cylinder.id == -1)
        else:
            scoped_query = scoped_query.filter(or_(Cylinder.area == team_filter, Cylinder.team == team_filter))

    if brand_filter:
        scoped_query = scoped_query.filter(Cylinder.brand == brand_filter)
    if equip_filter:
        scoped_query = scoped_query.filter(Cylinder.equipment == equip_filter)
    if loc_prefix_filter:
        scoped_query = scoped_query.filter(or_(
            Cylinder.location == loc_prefix_filter,
            Cylinder.location.ilike(f"{loc_prefix_filter}-%")
        ))

    total_count = scoped_query.count()
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages

    cyls = scoped_query.order_by(Cylinder.id.asc()).offset((page - 1) * per_page).limit(per_page).all()
    _enrich_cylinders(cyls)

    page_start = max(1, page - 2)
    page_end = min(total_pages, page + 2)
    page_numbers = list(range(page_start, page_end + 1))

    return render_template(
        'cylinders.html',
        cylinders=cyls,
        today_date=date.today(),
        my_area=my_area,
        show_my_area_filter=show_my_area_filter,
        filter_q=search_keyword,
        filter_team=team_filter,
        filter_brand=brand_filter,
        filter_equip=equip_filter,
        filter_loc_prefix=loc_prefix_filter,
        team_options=sorted(team_options_set),
        brand_options=sorted(brand_options_set),
        equip_options=sorted(equip_options_set),
        loc_prefix_options=sorted(loc_prefix_options_set),
        page=page,
        per_page=per_page,
        total_count=total_count,
        total_pages=total_pages,
        page_numbers=page_numbers,
        page_start_index=(page - 1) * per_page
    )

@app.route('/tasks')
@login_required
def tasks():
    view_mode = (request.args.get('view') or 'list').strip().lower()
    if view_mode not in ('list', 'guide'):
        view_mode = 'list'

    selected_tab = (request.args.get('tab') or 'zero').strip().lower()
    if selected_tab not in SHAKE_BUCKET_MAP:
        selected_tab = 'zero'

    page_text = (request.args.get('page') or '1').strip()
    page = int(page_text) if page_text.isdigit() and int(page_text) > 0 else 1
    per_page = 20

    keyword_input = (request.args.get('q') or '').strip()
    keyword_filter = keyword_input.lower()
    area_filter = (request.args.get('area') or '').strip()
    status_filter = (request.args.get('status') or '').strip().lower()
    my_area = (getattr(current_user, 'team', '') or '').strip()
    show_my_area_filter = not _is_management_user()

    all_cylinders = Cylinder.query.order_by(Cylinder.area.asc(), Cylinder.location.asc(), Cylinder.id.asc()).all()
    today_val = date.today()

    bucket_rows = {item['key']: [] for item in SHAKE_BUCKETS}
    bucket_stats = {
        item['key']: {
            'total': 0,
            'completed': 0,
            'pending': 0,
            'overdue': 0,
            'my_todo': 0
        }
        for item in SHAKE_BUCKETS
    }

    for cyl in all_cylinders:
        first_record = InspectRecord.query.filter_by(cylinder_id=cyl.id).order_by(InspectRecord.inspect_date.asc(), InspectRecord.id.asc()).first()
        if first_record is None:
            continue

        latest_record = InspectRecord.query.filter_by(cylinder_id=cyl.id)\
            .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
            .first()
        if latest_record is None:
            continue

        latest_max = max(latest_record.clamp_shake or 0.0, latest_record.open_shake or 0.0)
        bucket_key = _shake_bucket_key(latest_max)
        bucket_info = SHAKE_BUCKET_MAP[bucket_key]
        cycle_start, cycle_end = _cycle_window_by_frequency(
            bucket_info['frequency'],
            today_val,
            anchor_date=first_record.inspect_date.date() if isinstance(first_record.inspect_date, datetime) else today_val
        )

        cycle_start_dt = datetime.combine(cycle_start, datetime.min.time())
        cycle_end_dt = datetime.combine(cycle_end, datetime.max.time())

        cycle_record = InspectRecord.query.filter_by(cylinder_id=cyl.id)\
            .filter(InspectRecord.inspect_date >= cycle_start_dt)\
            .filter(InspectRecord.inspect_date <= cycle_end_dt)\
            .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
            .first()

        if cycle_record is not None:
            status = 'completed'
            status_text = '已完成'
        elif today_val > cycle_end:
            status = 'overdue'
            status_text = '逾期'
        else:
            status = 'pending'
            status_text = '待完成'

        row = {
            'id': cyl.id,
            'code': cyl.cylinder_code,
            'simple_name': _simple_cylinder_name(cyl),
            'area': cyl.area or cyl.team or '未分配',
            'location': cyl.location or '-',
            'model_type': cyl.model_type or cyl.cylinder_code or '-',
            'latest_open': _round_one(latest_record.open_shake) if latest_record else None,
            'latest_clamp': _round_one(latest_record.clamp_shake) if latest_record else None,
            'latest_time': latest_record.inspect_date.strftime('%Y-%m-%d %H:%M') if latest_record else '-',
            'cycle_start': cycle_start.strftime('%Y-%m-%d'),
            'cycle_end': cycle_end.strftime('%Y-%m-%d'),
            'status': status,
            'status_text': status_text,
            'cycle_done_time': cycle_record.inspect_date.strftime('%Y-%m-%d %H:%M') if cycle_record else '',
            'already_done': cycle_record is not None
        }

        bucket_rows[bucket_key].append(row)
        bucket_stats[bucket_key]['total'] += 1
        if status == 'completed':
            bucket_stats[bucket_key]['completed'] += 1
        elif status == 'overdue':
            bucket_stats[bucket_key]['overdue'] += 1
        else:
            bucket_stats[bucket_key]['pending'] += 1

        if my_area and (row['area'] or '').strip() == my_area and status in ('pending', 'overdue'):
            bucket_stats[bucket_key]['my_todo'] += 1

    all_rows_in_tab = bucket_rows.get(selected_tab, [])
    area_options = sorted({(r.get('area') or '').strip() for r in all_rows_in_tab if (r.get('area') or '').strip()})

    if keyword_filter or area_filter or status_filter:
        filtered_rows = []
        area_filter_lc = area_filter.lower()
        my_area_lc = my_area.lower()
        for row in all_rows_in_tab:
            search_text = f"{row.get('simple_name', '')} {row.get('area', '')} {row.get('location', '')} {row.get('model_type', '')} {row.get('code', '')}".lower()
            row_area_lc = (row.get('area') or '').strip().lower()
            row_status_lc = (row.get('status') or '').strip().lower()

            hit_keyword = (not keyword_filter) or (keyword_filter in search_text)
            if not area_filter:
                hit_area = True
            elif area_filter == '__mine__':
                hit_area = bool(my_area_lc) and row_area_lc == my_area_lc
            else:
                hit_area = row_area_lc == area_filter_lc
            hit_status = (not status_filter) or (row_status_lc == status_filter)

            if hit_keyword and hit_area and hit_status:
                filtered_rows.append(row)
        all_rows_in_tab = filtered_rows

    total_count = len(all_rows_in_tab)
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages
    current_rows = all_rows_in_tab[(page - 1) * per_page: page * per_page]

    page_start = max(1, page - 2)
    page_end = min(total_pages, page + 2)
    page_numbers = list(range(page_start, page_end + 1))
    current_bucket = SHAKE_BUCKET_MAP[selected_tab]
    task_guide = TaskGuide.query.order_by(TaskGuide.updated_at.desc(), TaskGuide.id.desc()).first()

    return render_template(
        'tasks.html',
        view_mode=view_mode,
        shake_buckets=SHAKE_BUCKETS,
        bucket_stats=bucket_stats,
        selected_tab=selected_tab,
        current_bucket=current_bucket,
        task_guide=task_guide,
        is_admin_user=bool(getattr(current_user, 'is_admin', False)),
        current_rows=current_rows,
        my_area=my_area,
        show_my_area_filter=show_my_area_filter,
        area_options=area_options,
        filter_q=keyword_input,
        filter_area=area_filter,
        filter_status=status_filter,
        today_date=today_val.strftime('%Y-%m-%d'),
        page=page,
        per_page=per_page,
        total_count=total_count,
        total_pages=total_pages,
        page_numbers=page_numbers,
        page_start_index=(page - 1) * per_page
    )


@app.route('/tasks/guide/update', methods=['POST'])
@login_required
def update_task_guide():
    if not getattr(current_user, 'is_admin', False):
        flash('仅管理员可编辑任务说明。')
        return redirect(url_for('tasks', view='guide'))

    title = (request.form.get('title') or '').strip() or '任务说明'
    requirement = (request.form.get('requirement') or '').strip()
    method = (request.form.get('method') or '').strip()
    remove_image = (request.form.get('remove_guide_image') or '') == '1'
    guide_image_file = request.files.get('guide_image')

    guide = TaskGuide.query.order_by(TaskGuide.updated_at.desc(), TaskGuide.id.desc()).first()
    if guide is None:
        guide = TaskGuide()
        db.session.add(guide)

    image_path = guide.image_path
    if remove_image and image_path:
        _delete_task_image(image_path)
        image_path = None

    if guide_image_file and guide_image_file.filename:
        try:
            new_image_path = _save_task_image(guide_image_file)
            if image_path:
                _delete_task_image(image_path)
            image_path = new_image_path
        except ValueError as ve:
            flash(str(ve))
            return redirect(url_for('tasks', view='guide'))
        except Exception:
            flash('任务说明图片上传失败，请重试。')
            return redirect(url_for('tasks', view='guide'))

    guide.title = title
    guide.requirement = requirement
    guide.method = method
    guide.image_path = image_path
    guide.updated_by = current_user.username
    guide.updated_at = datetime.now()

    db.session.commit()
    flash('任务说明已更新。')
    return redirect(url_for('tasks', view='guide'))


@app.route('/tasks/inspect', methods=['POST'])
@login_required
def tasks_inspect():
    cylinder_id_text = (request.form.get('cylinder_id') or '').strip()
    return_tab = (request.form.get('return_tab') or 'zero').strip().lower()
    return_page_text = (request.form.get('return_page') or '1').strip()
    return_page = int(return_page_text) if return_page_text.isdigit() and int(return_page_text) > 0 else 1
    return_q = (request.form.get('return_q') or '').strip()
    return_area = (request.form.get('return_area') or '').strip()
    return_status = (request.form.get('return_status') or '').strip().lower()
    if return_tab not in SHAKE_BUCKET_MAP:
        return_tab = 'zero'

    return_args = {
        'tab': return_tab,
        'page': return_page,
        'q': return_q,
        'area': return_area,
        'status': return_status,
    }

    if not cylinder_id_text.isdigit():
        flash('请选择有效的翻转缸。')
        return redirect(url_for('tasks', **return_args))

    cylinder_id = int(cylinder_id_text)
    cyl = Cylinder.query.get(cylinder_id)
    if cyl is None:
        flash('翻转缸不存在。')
        return redirect(url_for('tasks', **return_args))
    if not _can_record_change_for_cylinder(cyl):
        flash('仅可对本区域翻转缸记录变化点。')
        return redirect(url_for('tasks', **return_args))

    open_shake = _parse_numeric_value(request.form.get('open_shake', ''))
    clamp_shake = _parse_numeric_value(request.form.get('clamp_shake', ''))
    notes = (request.form.get('notes') or '').strip()
    allow_repeat = (request.form.get('allow_repeat') or '0').strip() == '1'

    if open_shake is None or clamp_shake is None:
        flash('请填写有效的打开位和夹紧位晃动量。')
        return redirect(url_for('tasks', **return_args))

    latest_record = InspectRecord.query.filter_by(cylinder_id=cyl.id)\
        .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
        .first()
    if latest_record is not None:
        latest_max = max(latest_record.clamp_shake or 0.0, latest_record.open_shake or 0.0)
        bucket_key = _shake_bucket_key(latest_max)
    else:
        bucket_key = return_tab if return_tab in SHAKE_BUCKET_MAP else 'zero'
    bucket_info = SHAKE_BUCKET_MAP[bucket_key]

    first_record = InspectRecord.query.filter_by(cylinder_id=cyl.id).order_by(InspectRecord.inspect_date.asc(), InspectRecord.id.asc()).first()
    anchor_day = first_record.inspect_date.date() if first_record and isinstance(first_record.inspect_date, datetime) else date.today()
    cycle_start, cycle_end = _cycle_window_by_frequency(bucket_info['frequency'], date.today(), anchor_date=anchor_day)
    cycle_start_dt = datetime.combine(cycle_start, datetime.min.time())
    cycle_end_dt = datetime.combine(cycle_end, datetime.max.time())
    existing_in_cycle = InspectRecord.query.filter_by(cylinder_id=cyl.id)\
        .filter(InspectRecord.inspect_date >= cycle_start_dt)\
        .filter(InspectRecord.inspect_date <= cycle_end_dt)\
        .order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc())\
        .first()
    if existing_in_cycle is not None and not allow_repeat:
        flash('本周期已录入，是否确定要再次录入？')
        return redirect(url_for('tasks', **return_args))

    now = datetime.now()
    record = InspectRecord(
        cylinder_id=cyl.id,
        clamp_shake=clamp_shake,
        open_shake=open_shake,
        inspector=current_user.team or current_user.username,
        notes=notes,
        inspect_date=now
    )
    db.session.add(record)
    db.session.flush()
    _sync_inspect_change_points(record)

    current_max = max(clamp_shake or 0.0, open_shake or 0.0)
    bucket_key = _shake_bucket_key(current_max)
    bucket_info = SHAKE_BUCKET_MAP[bucket_key]
    cyl.frequency = bucket_info['frequency']
    cyl.last_inspect_date = now.date()
    cyl.next_inspect_date = calc_next_date(now.date(), cyl.frequency)

    db.session.commit()
    _trigger_immediate_email_checks()
    flash('晃动量已录入，本周期状态已刷新。')
    return redirect(url_for('tasks', **return_args))


@app.route('/tasks/create', methods=['POST'])
@login_required
def create_special_task():
    title = (request.form.get('title') or '').strip()
    task_type = _normalize_task_type(request.form.get('task_type'))
    replace_mode = _normalize_replace_mode(request.form.get('replace_mode')) if task_type == 'replacement' else None
    period_cycle = _normalize_task_period(request.form.get('period_cycle'))
    content = (request.form.get('content') or '').strip()
    method = (request.form.get('method') or '').strip()
    standard = (request.form.get('standard') or '').strip()
    due_date_text = (request.form.get('due_date') or '').strip()
    cylinder_ids = request.form.getlist('cylinder_ids')
    task_image_file = request.files.get('task_image')

    if not title or not content:
        flash('请填写任务标题和任务内容。')
        return redirect(url_for('tasks'))

    if task_type == 'replacement' and not replace_mode:
        flash('更换类任务请选择“更换整机”或“更换部件”。')
        return redirect(url_for('tasks'))

    if not cylinder_ids:
        flash('请至少选择一个参与任务的翻转缸。')
        return redirect(url_for('tasks'))

    due_date_value = None
    if due_date_text:
        try:
            due_date_value = datetime.strptime(due_date_text, '%Y-%m-%d').date()
        except ValueError:
            flash('截止日期格式不正确。')
            return redirect(url_for('tasks'))

    task_image_path = None
    if task_image_file and task_image_file.filename:
        try:
            task_image_path = _save_task_image(task_image_file)
        except ValueError as ve:
            flash(str(ve))
            return redirect(url_for('tasks'))
        except Exception:
            flash('任务图片上传失败，请重试。')
            return redirect(url_for('tasks'))

    task = SpecialTask(
        title=title,
        task_type=task_type,
        replace_mode=replace_mode,
        period_cycle=period_cycle,
        content=content,
        method=method,
        standard=standard,
        task_image_path=task_image_path,
        due_date=due_date_value,
        creator=current_user.username
    )
    db.session.add(task)
    db.session.flush()

    fixed_fields = _build_fixed_task_fields(task_type)
    if fixed_fields:
        for field_key, field_label, field_type, required, sort_order in fixed_fields:
            db.session.add(TaskRecordField(
                task_id=task.id,
                field_key=field_key,
                field_label=field_label,
                field_type=field_type,
                required=required,
                sort_order=sort_order
            ))
    else:
        labels = request.form.getlist('field_labels[]')
        types = request.form.getlist('field_types[]')
        required_flags = request.form.getlist('field_requireds[]')
        valid_types = {'status', 'number', 'text'}

        field_count = 0
        for idx, label in enumerate(labels):
            label_text = (label or '').strip()
            if not label_text:
                continue
            field_type = (types[idx] if idx < len(types) else 'text').strip().lower()
            if field_type not in valid_types:
                field_type = 'text'
            required_flag = (required_flags[idx] if idx < len(required_flags) else '0') == '1'
            field_count += 1
            db.session.add(TaskRecordField(
                task_id=task.id,
                field_key=f'f{field_count}',
                field_label=label_text,
                field_type=field_type,
                required=required_flag,
                sort_order=field_count
            ))

        if field_count == 0:
            db.session.add(TaskRecordField(
                task_id=task.id,
                field_key='f1',
                field_label='执行记录',
                field_type='text',
                required=False,
                sort_order=1
            ))

    unique_ids = sorted({int(cid) for cid in cylinder_ids if str(cid).isdigit()})
    task_cycle_meta = _get_task_cycle_meta(task)
    for cid in unique_ids:
        db.session.add(TaskAssignment(
            task_id=task.id,
            cylinder_id=cid,
            cycle_key=task_cycle_meta['key'] if task_cycle_meta else None,
            cycle_start=task_cycle_meta['start'] if task_cycle_meta else None,
            cycle_end=task_cycle_meta['end'] if task_cycle_meta else None,
            progress_status='待实施',
            updated_by=current_user.username
        ))

    db.session.commit()
    flash('专项任务创建成功。')
    return redirect(url_for('tasks', task_id=task.id))


@app.route('/tasks/<int:task_id>/edit', methods=['POST'])
@login_required
def edit_special_task(task_id):
    task = SpecialTask.query.get_or_404(task_id)
    old_period_cycle = _normalize_task_period(getattr(task, 'period_cycle', None))

    title = (request.form.get('title') or '').strip()
    period_cycle = _normalize_task_period(request.form.get('period_cycle'))
    content = (request.form.get('content') or '').strip()
    method = (request.form.get('method') or '').strip()
    standard = (request.form.get('standard') or '').strip()
    due_date_text = (request.form.get('due_date') or '').strip()
    remove_task_image = (request.form.get('remove_task_image') or '') == '1'
    task_image_file = request.files.get('task_image')

    if not title or not content:
        flash('请填写任务标题和任务内容。')
        return redirect(url_for('tasks', task_id=task.id))

    due_date_value = None
    if due_date_text:
        try:
            due_date_value = datetime.strptime(due_date_text, '%Y-%m-%d').date()
        except ValueError:
            flash('截止日期格式不正确。')
            return redirect(url_for('tasks', task_id=task.id))

    current_image_path = task.task_image_path
    if remove_task_image and current_image_path:
        _delete_task_image(current_image_path)
        current_image_path = None

    if task_image_file and task_image_file.filename:
        try:
            new_image_path = _save_task_image(task_image_file)
            if current_image_path:
                _delete_task_image(current_image_path)
            current_image_path = new_image_path
        except ValueError as ve:
            flash(str(ve))
            return redirect(url_for('tasks', task_id=task.id))
        except Exception:
            flash('任务图片上传失败，请重试。')
            return redirect(url_for('tasks', task_id=task.id))

    task.title = title
    task.period_cycle = period_cycle
    task.content = content
    task.method = method
    task.standard = standard
    task.due_date = due_date_value
    task.task_image_path = current_image_path

    assignment_rows = TaskAssignment.query.filter_by(task_id=task.id).all()
    if period_cycle:
        _rollover_task_assignments_if_needed(task, assignment_rows)
    elif old_period_cycle and not period_cycle:
        for row in assignment_rows:
            row.cycle_key = None
            row.cycle_start = None
            row.cycle_end = None

    db.session.commit()
    flash('任务信息已更新。')
    return redirect(url_for('tasks', task_id=task.id))


@app.route('/tasks/<int:task_id>/delete', methods=['POST'])
@login_required
def delete_special_task(task_id):
    task = SpecialTask.query.get_or_404(task_id)

    if task.creator != current_user.username:
        flash('权限不足，仅任务创建人可删除任务。')
        return redirect(url_for('tasks', task_id=task.id))

    img_path = task.task_image_path
    db.session.delete(task)
    db.session.commit()

    if img_path:
        _delete_task_image(img_path)

    flash('任务已删除。')
    return redirect(url_for('tasks'))


@app.route('/tasks/<int:task_id>/republish', methods=['POST'])
@login_required
def republish_special_task(task_id):
    src_task = SpecialTask.query.get_or_404(task_id)

    if src_task.creator != current_user.username:
        flash('权限不足，仅任务创建人可再次发布该任务。')
        return redirect(url_for('tasks', task_id=src_task.id))

    new_title = (request.form.get('new_title') or '').strip() or f"{src_task.title}（再次发布）"
    due_date_text = (request.form.get('new_due_date') or '').strip()
    copy_image = (request.form.get('copy_image') or '1') == '1'

    due_date_value = None
    if due_date_text:
        try:
            due_date_value = datetime.strptime(due_date_text, '%Y-%m-%d').date()
        except ValueError:
            flash('截止日期格式不正确。')
            return redirect(url_for('tasks', task_id=src_task.id))

    cloned_image_path = _clone_task_image(src_task.task_image_path) if copy_image else None

    new_task = SpecialTask(
        title=new_title,
        task_type=_normalize_task_type(getattr(src_task, 'task_type', None)),
        replace_mode=_normalize_replace_mode(getattr(src_task, 'replace_mode', None)),
        period_cycle=_normalize_task_period(getattr(src_task, 'period_cycle', None)),
        content=src_task.content,
        method=src_task.method,
        standard=src_task.standard,
        task_image_path=cloned_image_path,
        due_date=due_date_value,
        creator=current_user.username
    )
    db.session.add(new_task)
    db.session.flush()

    src_fields = TaskRecordField.query.filter_by(task_id=src_task.id).order_by(TaskRecordField.sort_order.asc(), TaskRecordField.id.asc()).all()
    for f in src_fields:
        db.session.add(TaskRecordField(
            task_id=new_task.id,
            field_key=f.field_key,
            field_label=f.field_label,
            field_type=f.field_type,
            required=f.required,
            sort_order=f.sort_order
        ))

    src_assignments = TaskAssignment.query.filter_by(task_id=src_task.id).all()
    unique_ids = sorted({a.cylinder_id for a in src_assignments})
    task_cycle_meta = _get_task_cycle_meta(new_task)
    for cid in unique_ids:
        db.session.add(TaskAssignment(
            task_id=new_task.id,
            cylinder_id=cid,
            cycle_key=task_cycle_meta['key'] if task_cycle_meta else None,
            cycle_start=task_cycle_meta['start'] if task_cycle_meta else None,
            cycle_end=task_cycle_meta['end'] if task_cycle_meta else None,
            progress_status='待实施',
            updated_by=current_user.username
        ))

    db.session.commit()
    flash('已根据当前任务快速创建新任务。')
    return redirect(url_for('tasks', task_id=new_task.id))


@app.route('/tasks/<int:task_id>/assignment/<int:assignment_id>/update', methods=['POST'])
@login_required
def update_task_assignment(task_id, assignment_id):
    assignment = TaskAssignment.query.get_or_404(assignment_id)
    if assignment.task_id != task_id:
        flash('任务明细与任务不匹配。')
        return redirect(url_for('tasks', task_id=task_id))

    task = assignment.task
    if assignment.cylinder is None or not _can_record_change_for_cylinder(assignment.cylinder):
        flash('仅可对本区域翻转缸记录变化点。')
        return redirect(url_for('tasks', task_id=task_id))

    _rollover_task_assignments_if_needed(task, [assignment])

    previous_status = (assignment.progress_status or '待实施').strip()
    selected_status = (request.form.get('progress_status') or '待实施').strip()
    if selected_status not in ('待实施', '完成', '逾期', '取消'):
        selected_status = '待实施'
    assignment.progress_status = selected_status
    assignment.remarks = (request.form.get('remarks') or '').strip()
    assignment.updated_by = current_user.username

    task_type = _normalize_task_type(getattr(task, 'task_type', None) if task else None)
    replace_mode = _normalize_replace_mode(getattr(task, 'replace_mode', None) if task else None)

    fields = TaskRecordField.query.filter_by(task_id=task_id).all()
    existing_map = {v.field_key: v for v in assignment.values}
    field_value_map = {}

    for field in fields:
        field_value = (request.form.get(f'value_{field.field_key}') or '').strip()
        field_value_map[field.field_key] = field_value
        if field.required and not field_value:
            flash(f'字段“{field.field_label}”为必填项。')
            return redirect(url_for(
                'tasks',
                task_id=task_id,
                status=(request.form.get('filter_status') or '').strip(),
                area=(request.form.get('filter_area') or '').strip(),
                keyword=(request.form.get('filter_keyword') or '').strip()
            ))

        existing = existing_map.get(field.field_key)
        if field_value:
            if existing:
                existing.value_text = field_value
            else:
                db.session.add(TaskValue(assignment_id=assignment.id, field_key=field.field_key, value_text=field_value))
        elif existing:
            db.session.delete(existing)

    task_title = assignment.task.title if assignment.task else f'任务{task_id}'
    event_type_for_numeric = 'task'
    event_desc_prefix = f"任务[{task_title}]记录"
    if task_type == 'shake_check':
        event_type_for_numeric = 'inspect'
        event_desc_prefix = f"任务[{task_title}]晃动量检查"
    elif task_type == 'replacement':
        event_type_for_numeric = 'replace'
        mode_label = TASK_REPLACE_MODE_LABELS.get(replace_mode, '更换任务')
        event_desc_prefix = f"任务[{task_title}]({mode_label})"

    for field in fields:
        field_value = field_value_map.get(field.field_key, '')
        if not field_value:
            continue
        if field.field_type != 'number':
            continue

        numeric_value = _parse_numeric_value(field_value)
        if numeric_value is None:
            continue

        metric_name = _normalize_metric_name(field.field_label, field.field_key)
        previous_value = _latest_metric_value(assignment.cylinder_id, metric_name)
        if previous_value is None or abs(numeric_value - previous_value) >= 0.05:
            _create_change_point(
                cylinder_id=assignment.cylinder_id,
                event_type=event_type_for_numeric,
                metric_name=metric_name,
                value_numeric=numeric_value,
                description=f"{event_desc_prefix}：{metric_name} {numeric_value:.1f}mm",
                operator=current_user.team or current_user.username,
                source_type='task',
                source_ref=f"{assignment.id}:{field.field_key}:{task_type}",
                event_time=datetime.now()
            )

    if task_type == 'replacement' and previous_status != '完成' and selected_status == '完成':
        mode_label = TASK_REPLACE_MODE_LABELS.get(replace_mode, '更换类任务')
        replace_desc = f"任务[{task_title}]完成：{mode_label}" + (f"；{assignment.remarks}" if assignment.remarks else '')
        _upsert_change_point(
            event_key=f"task-replace-done:{assignment.id}",
            cylinder_id=assignment.cylinder_id,
            event_time=datetime.now(),
            event_type='replace',
            metric_name=None,
            value_numeric=None,
            description=replace_desc,
            operator=current_user.team or current_user.username,
            source_type='task',
            source_ref=f"{assignment.id}:done"
        )

    repair_text_list = []
    if assignment.remarks:
        repair_text_list.append(assignment.remarks)
    for field in fields:
        value_text = field_value_map.get(field.field_key, '')
        if value_text:
            repair_text_list.append(f"{field.field_label}:{value_text}")

    has_repair_keyword = any(('维修' in txt or '修复' in txt) for txt in repair_text_list)
    if has_repair_keyword:
        repair_desc = f"任务[{task_title}]记录维修：{assignment.remarks or '详见任务字段'}"
        recent_repair = ChangePoint.query.filter_by(
            cylinder_id=assignment.cylinder_id,
            event_type='repair',
            source_type='task',
            source_ref=str(assignment.id)
        ).order_by(ChangePoint.event_time.desc(), ChangePoint.id.desc()).first()
        if not recent_repair or (recent_repair.description or '') != repair_desc:
            _create_change_point(
                cylinder_id=assignment.cylinder_id,
                event_type='repair',
                metric_name=None,
                value_numeric=None,
                description=repair_desc,
                operator=current_user.team or current_user.username,
                source_type='task',
                source_ref=str(assignment.id),
                event_time=datetime.now()
            )

    db.session.commit()
    flash('任务进展已更新。')
    return redirect(url_for(
        'tasks',
        task_id=task_id,
        status=(request.form.get('filter_status') or '').strip(),
        area=(request.form.get('filter_area') or '').strip(),
        keyword=(request.form.get('filter_keyword') or '').strip()
    ))

@app.route('/api/cylinders', methods=['GET'])
@login_required
def api_cylinders():
    cyls = _cylinder_scope_query().order_by(Cylinder.area.asc(), Cylinder.location.asc(), Cylinder.id.asc()).all()
    _enrich_cylinders(cyls)
    data = [{
        'id': c.id,
        'code': c.cylinder_code,
        'simple_name': _simple_cylinder_name(c),
        'area': c.area or c.team or '',
        'location': c.location,
        'model_type': c.model_type or '',
        'max_shake': _round_one(getattr(c, 'max_shake', 0.0)) or 0.0,
        'team': c.team,
        'frequency': c.frequency,
        'alert_threshold': c.alert_threshold,
        'last_inspect': str(c.last_inspect_date) if c.last_inspect_date else '',
        'next_inspect': str(c.next_inspect_date) if c.next_inspect_date else ''
    } for c in cyls]
    return jsonify(data)

@app.route('/inspect', methods=['POST'])
@login_required
def inspect():
    cylinder_id = request.form.get('cylinder_id')
    clamp_shake = _parse_numeric_value(request.form.get('clamp_shake', 0)) or 0.0
    open_shake = _parse_numeric_value(request.form.get('open_shake', 0)) or 0.0
    notes = request.form.get('notes')
    
    cyl = Cylinder.query.get(cylinder_id)
    if cyl is None or not _can_record_change_for_cylinder(cyl):
        flash('无权限操作该气缸。')
        return redirect(url_for('tasks'))
    now = datetime.now()
    
    record = InspectRecord(
        cylinder_id=cyl.id,
        clamp_shake=clamp_shake,
        open_shake=open_shake,
        inspector=current_user.team or current_user.username,
        notes=notes,
        inspect_date=now
    )
    db.session.add(record)
    db.session.flush()
    _sync_inspect_change_points(record)
    
    # 根据频次规则更新该气缸的检查频次
    max_shake = max(clamp_shake, open_shake)
    from models import FrequencyRule
    rules = FrequencyRule.query.all()
    for rule in rules:
        if rule.min_shake <= max_shake < rule.max_shake:
            cyl.frequency = rule.frequency
            break
    
    cyl.last_inspect_date = now.date()
    cyl.next_inspect_date = calc_next_date(now.date(), cyl.frequency)
    db.session.commit()
    _trigger_immediate_email_checks()
    flash('点检记录添加成功！')
    return redirect(url_for('tasks'))

@app.route('/replace', methods=['POST'])
@login_required
def replace():
    cylinder_id = request.form.get('cylinder_id')
    reason = request.form.get('reason')
    clamp_shake = _parse_numeric_value(request.form.get('clamp_shake', ''))
    open_shake = _parse_numeric_value(request.form.get('open_shake', ''))
    clamp_shake = 0.0 if clamp_shake is None else clamp_shake
    open_shake = 0.0 if open_shake is None else open_shake
    
    cyl = Cylinder.query.get(cylinder_id)
    if cyl is None or not _can_record_change_for_cylinder(cyl):
        flash('无权限操作该气缸。')
        return redirect(url_for('tasks'))
    now = datetime.now()
    
    repl = ReplacementRecord(
        cylinder_id=cyl.id,
        reason=reason,
        clamp_shake=clamp_shake,
        open_shake=open_shake,
        replacer=current_user.team or current_user.username,
        replace_date=now
    )
    db.session.add(repl)
    db.session.flush()
    _sync_replace_change_points(repl)
    
    cyl.installation_date = now.date()
    # next inspect date can be reset based on today
    cyl.next_inspect_date = calc_next_date(now.date(), cyl.frequency)
    db.session.commit()
    _trigger_immediate_email_checks()
    flash('更换记录已保存。')
    return redirect(url_for('tasks'))

@app.route('/batch_update_cylinders', methods=['POST'])
@login_required
def batch_update_cylinders():
    ids_str = request.form.get('cylinder_ids')
    if not ids_str:
        flash('未选择任何台账')
        return redirect(url_for('cylinders'))

    area = request.form.get('area', '').strip()
    team = request.form.get('team', '').strip()
    brand = request.form.get('brand', '').strip()
    equipment = request.form.get('equipment', '').strip()

    id_list = [int(i) for i in ids_str.split(',') if i.strip().isdigit()]
    if not id_list:
        flash('无效的请求')
        return redirect(url_for('cylinders'))

    updated_count = 0
    cyls = Cylinder.query.filter(Cylinder.id.in_(id_list)).all()
    
    for c in cyls:
        changed = False
        change_items = []
        if area:
            if (c.area or '') != area:
                change_items.append(_build_edit_change_desc(c.area, area, '区域'))
            c.area = area
            changed = True
        if team:
            if (c.team or '') != team:
                change_items.append(_build_edit_change_desc(c.team, team, '班组'))
            c.team = team
            changed = True
        if brand:
            if (c.brand or '') != brand:
                change_items.append(_build_edit_change_desc(c.brand, brand, '品牌'))
            c.brand = brand
            changed = True
        if equipment:
            if (c.equipment or '') != equipment:
                change_items.append(_build_edit_change_desc(c.equipment, equipment, '所属设备'))
            c.equipment = equipment
            changed = True
            
        if changed:
            updated_count += 1
            change_items = [item for item in change_items if item]
            if change_items and _can_record_change_for_cylinder(c):
                _create_change_point(
                    cylinder_id=c.id,
                    event_type='edit',
                    metric_name=None,
                    value_numeric=None,
                    description='批量台账更新：' + '；'.join(change_items),
                    operator=current_user.team or current_user.username,
                    source_type='batch_edit',
                    source_ref=str(c.id),
                    event_time=datetime.now()
                )
            
    db.session.commit()
    flash(f'成功批量更新了 {updated_count} 条台账信息。(共选中 {len(id_list)} 条)')
    
    return redirect(url_for('cylinders'))

@app.route('/trends')
@login_required
def trends():
    cid = request.args.get('cid', '')
    return render_template(
        'trends.html',
        preselect_cid=cid,
        change_type_labels=CHANGE_TYPE_LABELS,
        change_type_colors=CHANGE_TYPE_COLORS
    )


@app.route('/api/change-points', methods=['GET'])
@login_required
def api_change_points():
    cylinder_id_text = (request.args.get('cylinder_id') or '').strip()
    event_type = (request.args.get('event_type') or '').strip()
    keyword = (request.args.get('keyword') or '').strip()
    start_time_text = (request.args.get('start_time') or '').strip()
    end_time_text = (request.args.get('end_time') or '').strip()

    cylinder_id = int(cylinder_id_text) if cylinder_id_text.isdigit() else None

    def parse_dt(dt_text, end=False):
        if not dt_text:
            return None
        try:
            if len(dt_text) == 10:
                parsed = datetime.strptime(dt_text, '%Y-%m-%d')
            else:
                parsed = datetime.strptime(dt_text, '%Y-%m-%dT%H:%M')
            if end and len(dt_text) == 10:
                return parsed + timedelta(days=1) - timedelta(seconds=1)
            return parsed
        except ValueError:
            return None

    start_time = parse_dt(start_time_text)
    end_time = parse_dt(end_time_text, end=True)

    if cylinder_id is not None and not _is_management_user():
        scoped_cyl = _cylinder_scope_query().filter(Cylinder.id == cylinder_id).first()
        if scoped_cyl is None:
            return jsonify({'events': [], 'chart_events': [], 'type_options': []})

    query = db.session.query(ChangePoint, Cylinder).join(Cylinder, ChangePoint.cylinder_id == Cylinder.id)
    if not _is_management_user():
        team_name = (getattr(current_user, 'team', '') or '').strip()
        query = query.filter(or_(Cylinder.area == team_name, Cylinder.team == team_name))
    if cylinder_id is not None:
        query = query.filter(ChangePoint.cylinder_id == cylinder_id)
    if event_type and event_type in CHANGE_TYPE_LABELS:
        query = query.filter(ChangePoint.event_type == event_type)
    if start_time:
        query = query.filter(ChangePoint.event_time >= start_time)
    if end_time:
        query = query.filter(ChangePoint.event_time <= end_time)
    if keyword:
        like_kw = f"%{keyword}%"
        query = query.filter(or_(
            Cylinder.cylinder_code.ilike(like_kw),
            Cylinder.location.ilike(like_kw),
            Cylinder.model_type.ilike(like_kw),
            ChangePoint.metric_name.ilike(like_kw),
            ChangePoint.description.ilike(like_kw),
            ChangePoint.operator.ilike(like_kw)
        ))

    rows = query.order_by(ChangePoint.event_time.desc(), ChangePoint.id.desc()).all()

    events_desc = []
    for cp, cyl in rows:
        value_numeric = _round_one(cp.value_numeric)
        events_desc.append({
            'id': cp.id,
            'cylinder_id': cp.cylinder_id,
            'cylinder_code': cyl.cylinder_code,
            'cylinder_location': cyl.location,
            'cylinder_simple': _simple_cylinder_name(cyl),
            'event_time': _to_datetime(cp.event_time).strftime('%Y-%m-%d'),
            'event_type': cp.event_type,
            'event_type_label': CHANGE_TYPE_LABELS.get(cp.event_type, cp.event_type),
            'event_color': CHANGE_TYPE_COLORS.get(cp.event_type, '#64748b'),
            'metric_name': cp.metric_name or '',
            'numeric_value': value_numeric,
            'description': cp.description or '',
            'operator': cp.operator or '',
            'source_type': cp.source_type or '',
            'source_ref': cp.source_ref or '',
            'is_numeric': value_numeric is not None
        })

    events_asc = list(reversed(events_desc))

    return jsonify({
        'events': events_desc,
        'chart_events': events_asc,
        'type_options': [
            {'value': key, 'label': val, 'color': CHANGE_TYPE_COLORS.get(key, '#64748b')}
            for key, val in CHANGE_TYPE_LABELS.items()
        ]
    })


@app.route('/change-points/add', methods=['POST'])
@login_required
def add_change_point():
    cylinder_id_text = (request.form.get('cylinder_id') or '').strip()
    event_type = (request.form.get('event_type') or 'manual').strip()
    metric_name = (request.form.get('metric_name') or '').strip()
    numeric_value_text = (request.form.get('numeric_value') or '').strip()
    open_shake_text = (request.form.get('open_shake') or '').strip()
    clamp_shake_text = (request.form.get('clamp_shake') or '').strip()
    description = (request.form.get('description') or '').strip()
    event_time_text = (request.form.get('event_time') or '').strip()

    if not cylinder_id_text.isdigit():
        flash('请选择有效的气缸。')
        return redirect(url_for('trends'))

    cylinder_id = int(cylinder_id_text)
    cyl = Cylinder.query.get(cylinder_id)
    if cyl is None or not _can_record_change_for_cylinder(cyl):
        flash('无权限操作该气缸。')
        return redirect(url_for('trends'))

    if event_type not in CHANGE_TYPE_LABELS:
        event_type = 'manual'

    event_time = datetime.now()
    if event_time_text:
        try:
            if len(event_time_text) == 10:
                event_time = datetime.strptime(event_time_text, '%Y-%m-%d')
            else:
                event_time = datetime.strptime(event_time_text, '%Y-%m-%dT%H:%M')
        except ValueError:
            pass

    operator_name = current_user.team or current_user.username

    if event_type == 'inspect':
        open_shake = _parse_numeric_value(open_shake_text)
        clamp_shake = _parse_numeric_value(clamp_shake_text)
        if open_shake is None or clamp_shake is None:
            flash('晃动量类型请同时填写打开位与夹紧位晃动量。')
            return redirect(url_for('trends', cid=cylinder_id))

        open_desc = f"手动录入：打开位晃动量 {_round_one(open_shake):.1f}mm"
        clamp_desc = f"手动录入：夹紧位晃动量 {_round_one(clamp_shake):.1f}mm"
        if description:
            open_desc = f"{open_desc}；{description}"
            clamp_desc = f"{clamp_desc}；{description}"

        _create_change_point(
            cylinder_id=cylinder_id,
            event_type='inspect',
            metric_name='打开位晃动量',
            value_numeric=open_shake,
            description=open_desc,
            operator=operator_name,
            source_type='manual',
            source_ref=str(current_user.id),
            event_time=event_time
        )
        _create_change_point(
            cylinder_id=cylinder_id,
            event_type='inspect',
            metric_name='夹紧位晃动量',
            value_numeric=clamp_shake,
            description=clamp_desc,
            operator=operator_name,
            source_type='manual',
            source_ref=str(current_user.id),
            event_time=event_time
        )
    else:
        numeric_value = _parse_numeric_value(numeric_value_text)
        _create_change_point(
            cylinder_id=cylinder_id,
            event_type=event_type,
            metric_name=metric_name,
            value_numeric=numeric_value,
            description=description,
            operator=operator_name,
            source_type='manual',
            source_ref=str(current_user.id),
            event_time=event_time
        )

    db.session.commit()
    _trigger_immediate_email_checks()
    flash('变化点记录已添加。')
    return redirect(url_for('trends', cid=cylinder_id))


@app.route('/change-points/<int:change_point_id>/edit', methods=['POST'])
@login_required
def edit_change_point(change_point_id):
    point = ChangePoint.query.get_or_404(change_point_id)
    if not _can_record_change_for_cylinder(point.cylinder):
        flash('无权限修改该变化点。')
        return redirect(url_for('trends'))

    event_type = (request.form.get('event_type') or point.event_type or 'manual').strip()
    metric_name = (request.form.get('metric_name') or '').strip()
    numeric_value_text = (request.form.get('numeric_value') or '').strip()
    description = (request.form.get('description') or '').strip()
    event_time_text = (request.form.get('event_time') or '').strip()

    if event_type not in CHANGE_TYPE_LABELS:
        event_type = 'manual'

    event_time = point.event_time or datetime.now()
    if event_time_text:
        try:
            if len(event_time_text) == 10:
                event_time = datetime.strptime(event_time_text, '%Y-%m-%d')
            else:
                event_time = datetime.strptime(event_time_text, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('变化时间格式不正确，已保留原时间。')

    point.event_type = event_type
    point.metric_name = metric_name or None
    point.value_numeric = _parse_numeric_value(numeric_value_text)
    point.description = description or None
    point.event_time = event_time
    point.operator = current_user.team or current_user.username

    db.session.commit()
    flash('变化点已更新。')
    return redirect(url_for('trends', cid=point.cylinder_id))


@app.route('/api/trends/<int:cylinder_id>')
@login_required
def api_trends(cylinder_id):
    cyl = Cylinder.query.get(cylinder_id)
    if cyl is None or not _can_access_cylinder_row(cyl):
        return jsonify({'cylinder_info': {}, 'events': [], 'table_events': []})

    points = ChangePoint.query.filter_by(cylinder_id=cylinder_id).order_by(ChangePoint.event_time.asc(), ChangePoint.id.asc()).all()
    cyl_info = {}
    if cyl:
        cyl_info = {
            'code': cyl.cylinder_code,
            'location': cyl.location,
            'area': cyl.area,
            'model_type': cyl.model_type,
            'brand': cyl.brand,
            'equipment': cyl.equipment,
            'team': cyl.team,
            'frequency': cyl.frequency
        }

    events = []
    for p in points:
        events.append({
            'id': p.id,
            'date': _to_datetime(p.event_time).strftime('%Y-%m-%d %H:%M:%S'),
            'type': p.event_type,
            'metric_name': p.metric_name or '',
            'value': _round_one(p.value_numeric),
            'user': p.operator or '',
            'notes': p.description or ''
        })

    table_events = list(reversed(events))
    return jsonify({
        'cylinder_info': cyl_info,
        'events': events,
        'table_events': table_events
    })

@app.route('/record/delete/<int:id>', methods=['POST'])
@login_required
def delete_record(id):
    record = InspectRecord.query.get_or_404(id)
    ChangePoint.query.filter(
        ChangePoint.source_type == 'inspect',
        ChangePoint.source_ref == str(record.id)
    ).delete(synchronize_session=False)
    db.session.delete(record)
    db.session.commit()
    flash('巡检记录已删除。')
    return redirect(request.referrer or url_for('trends'))

@app.route('/record/edit/<int:id>', methods=['POST'])
@login_required
def edit_record(id):
    record = InspectRecord.query.get_or_404(id)
    record.clamp_shake = _parse_numeric_value(request.form.get('clamp_shake', 0)) or 0.0
    record.open_shake = _parse_numeric_value(request.form.get('open_shake', 0)) or 0.0
    record.notes = request.form.get('notes')
    _sync_inspect_change_points(record)
    db.session.commit()
    flash('巡检记录已修改。')
    return redirect(request.referrer or url_for('trends'))

@app.route('/cylinders/export', methods=['GET'])
@login_required
def export_cylinders():
    cyls = Cylinder.query.order_by(Cylinder.id.asc()).all()
    rows = []
    for idx, c in enumerate(cyls, start=1):
        rows.append({
            '序号': idx,
            '区域': c.area or c.team or '',
            '工位': c.location or '',
            '气缸型号': c.model_type or c.cylinder_code or '',
            '所属设备': c.equipment or '',
            '品牌': c.brand or ''
        })

    df = pd.DataFrame(rows, columns=['序号', '区域', '工位', '气缸型号', '所属设备', '品牌'])
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='台账')
    output.seek(0)

    filename = f"cylinders_{date.today().strftime('%Y%m%d')}.xlsx"
    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    return response

@app.route('/import', methods=['POST'])
@login_required
def import_data():
    if 'file' not in request.files:
        flash('没有检测到文件')
        return redirect(url_for('cylinders'))
        
    file = request.files['file']
    if file.filename == '':
        flash('未选择文件')
        return redirect(url_for('cylinders'))
        
    original_filename = file.filename.lower()
    if file and (original_filename.endswith('.csv') or original_filename.endswith('.xlsx') or original_filename.endswith('.xls')):
        try:
            if original_filename.endswith('.csv'):
                try:
                    df = pd.read_csv(file, encoding='utf-8-sig')
                except UnicodeDecodeError:
                    file.seek(0)
                    df = pd.read_csv(file, encoding='gbk')
            else:
                df = pd.read_excel(file)
            
            # 填充缺失值，防止将 NaN 视作字符串 'nan'
            df = df.fillna('')
                
            for i, row in df.iterrows():
                # 按用户指定的列顺序（从左到右索引，兼容部分表头可能改变的情况）
                area = str(row.iloc[0]).strip() if len(row) > 0 else ''
                loc = str(row.iloc[1]).strip() if len(row) > 1 else ''
                loc = format_location(loc)
                model_type = str(row.iloc[2]).strip() if len(row) > 2 else ''
                brand = str(row.iloc[3]).strip() if len(row) > 3 else ''
                equip = str(row.iloc[4]).strip() if len(row) > 4 else ''
                
                open_shake_str = str(row.iloc[5]).strip() if len(row) > 5 else ''
                clamp_shake_str = str(row.iloc[6]).strip() if len(row) > 6 else ''
                
                # 容错：去除表头中可能作为名称误导入的数据 (如果值刚好和表头名字差不多)
                if area == '区域' and loc == '工位':
                    continue

                if not area and not loc and not model_type:
                    continue # 空行跳过
                
                # 使用 区域-设备-工位-型号 生成唯一识别号
                parts = [p for p in (area, equip, loc, model_type) if p]
                code = "-".join(parts)
                
                if code.endswith('.0'): 
                    code = code[:-2]
                
                cyl = Cylinder.query.filter_by(cylinder_code=code).first()
                if not cyl:
                    cyl = Cylinder(cylinder_code=code)
                    db.session.add(cyl)
                
                # 更新各个字段
                if area: cyl.area = area
                if loc: cyl.location = loc
                if equip: cyl.equipment = equip
                if model_type: cyl.model_type = model_type
                if brand: cyl.brand = brand
                cyl.team = area # 隐式让前端的责任班组对应区域

                # 处理新的晃动量格式数据
                if (open_shake_str and open_shake_str != 'nan') or (clamp_shake_str and clamp_shake_str != 'nan'):
                    try:
                        open_val = float(open_shake_str) if open_shake_str and open_shake_str != 'nan' else 0.0
                        clamp_val = float(clamp_shake_str) if clamp_shake_str and clamp_shake_str != 'nan' else 0.0
                        
                        record = InspectRecord(
                            cylinder=cyl,
                            clamp_shake=clamp_val,
                            open_shake=open_val,
                            inspector=current_user.username if getattr(current_user, 'is_authenticated', False) else 'System',
                            notes='批量导入附带初始数据'
                        )
                        db.session.add(record)
                        
                        cyl.last_inspect_date = date.today()
                        cyl.max_shake = max(getattr(cyl, 'max_shake', 0), open_val, clamp_val)
                        
                    except ValueError:
                        pass
                
            db.session.commit()
            flash('台账批量导入成功', 'success')
        except Exception as e:
            flash(f'导入错误: {str(e)}', 'danger')
    else:
        flash('文件格式不受支持，请上传 .xlsx 或 .csv 文件', 'danger')
            
    return redirect(url_for('cylinders'))

@app.route('/cylinder/add', methods=['POST'])
@login_required
def add_cylinder():
    area = request.form.get('area', '').strip()
    equipment = request.form.get('equipment', '').strip()
    model_type = request.form.get('model_type', '').strip()
    location = format_location(request.form.get('location', '').strip())
    brand = request.form.get('brand', '').strip()
    frequency = request.form.get('frequency', 'week')
    
    code = request.form.get('cylinder_code', '').strip()
    if not code:
        parts = [p for p in (area, equipment, location, model_type) if p]
        code = "-".join(parts)
        if not code:
            flash('必须提供基础信息以生成主键代号。')
            return redirect(url_for('cylinders'))

    if Cylinder.query.filter_by(cylinder_code=code).first():
        flash('气缸编号已存在，无法重复添加。')
    else:
        cyl = Cylinder(
            cylinder_code=code, 
            location=location,
            area=area,
            equipment=equipment,
            model_type=model_type,
            brand=brand,
            team=area or '通用', 
            frequency=frequency
        )
        db.session.add(cyl)
        db.session.commit()
        flash('手动添加气缸成功。')
    return redirect(url_for('cylinders'))
@app.route('/cylinder/edit/<int:id>', methods=['POST'])
@login_required
def edit_cylinder(id):
    cyl = Cylinder.query.get_or_404(id)
    old_location = cyl.location
    old_model_type = cyl.model_type
    old_area = cyl.area
    old_brand = cyl.brand
    old_equipment = cyl.equipment

    new_location = format_location(request.form.get('location'))
    new_model_type = request.form.get('model_type') or ''
    new_area = request.form.get('area') or ''
    new_brand = request.form.get('brand') or ''
    new_equipment = request.form.get('equipment') or ''

    cyl.location = new_location
    cyl.model_type = new_model_type
    cyl.area = new_area
    cyl.brand = new_brand
    cyl.equipment = new_equipment
    
    today = date.today()
    cyl.next_inspect_date = calc_next_date(cyl.last_inspect_date or today, cyl.frequency)

    change_items = [
        _build_edit_change_desc(old_location, new_location, '工位'),
        _build_edit_change_desc(old_model_type, new_model_type, '气缸型号'),
        _build_edit_change_desc(old_area, new_area, '区域'),
        _build_edit_change_desc(old_brand, new_brand, '品牌'),
        _build_edit_change_desc(old_equipment, new_equipment, '所属设备')
    ]
    change_items = [item for item in change_items if item]
    if change_items:
        _create_change_point(
            cylinder_id=cyl.id,
            event_type='edit',
            metric_name=None,
            value_numeric=None,
            description='台账信息修改：' + '；'.join(change_items),
            operator=current_user.team or current_user.username,
            source_type='cylinder_edit',
            source_ref=str(cyl.id),
            event_time=datetime.now()
        )
    
    db.session.commit()
    flash('气缸信息已更新。')
    return redirect(url_for('cylinders'))

@app.route('/cylinder/delete/<int:id>', methods=['POST'])
@login_required
def delete_cylinder(id):
    cyl = Cylinder.query.get_or_404(id)
    ChangePoint.query.filter_by(cylinder_id=id).delete()
    InspectRecord.query.filter_by(cylinder_id=id).delete()
    ReplacementRecord.query.filter_by(cylinder_id=id).delete()
    db.session.delete(cyl)
    db.session.commit()
    flash('气缸及相关记录删除成功。')
    return redirect(url_for('cylinders'))

@app.route('/cylinder/batch_delete', methods=['POST'])
@login_required
def batch_delete_cylinders():
    cylinder_ids = request.form.getlist('cylinder_ids')
    if not cylinder_ids:
        flash('未选择任何台账记录', 'warning')
        return redirect(url_for('cylinders'))
        
    for cid in cylinder_ids:
        cyl = Cylinder.query.get(int(cid))
        if cyl:
            ChangePoint.query.filter_by(cylinder_id=cyl.id).delete()
            InspectRecord.query.filter_by(cylinder_id=cyl.id).delete()
            ReplacementRecord.query.filter_by(cylinder_id=cyl.id).delete()
            db.session.delete(cyl)
            
    db.session.commit()
    flash(f'成功批量删除了 {len(cylinder_ids)} 条台账记录。', 'success')
    return redirect(url_for('cylinders'))

def setup_database():
    with app.app_context():
        db.create_all()
        _ensure_schema_compatibility()
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            user = User(username='admin', password=generate_password_hash('admin123'), team='管理组', is_admin=True)
            db.session.add(user)
            db.session.commit()
        elif hasattr(admin_user, 'is_admin') and not admin_user.is_admin:
            admin_user.is_admin = True
            db.session.commit()
        else:
            db.session.commit()

        all_users = User.query.filter_by(team='ALL').all()
        if all_users:
            for row in all_users:
                row.team = '管理组'
            db.session.commit()

setup_database()


def _can_manage_email_rule(rule):
    return bool(rule and rule.owner_user_id == current_user.id)


def _normalize_email_logic(raw_logic):
    val = (raw_logic or 'and').strip().lower()
    return val if val in ('and', 'or') else 'and'


def _normalize_email_condition_type(raw_type):
    val = (raw_type or '').strip()
    return val if val in EMAIL_CONDITION_LABELS else None


def _parse_optional_float(raw_text):
    txt = (raw_text or '').strip()
    if not txt:
        return None
    try:
        return float(txt)
    except ValueError:
        return None


def _normalize_schedule_type(raw_text):
    val = (raw_text or 'daily').strip().lower()
    return val if val in ('daily', 'weekly', 'once') else 'daily'


def _normalize_schedule_time(raw_text):
    text_val = (raw_text or '').strip()
    if not text_val:
        return '08:00'
    match = re.match(r'^(\d{1,2}):(\d{1,2})$', text_val)
    if not match:
        return '08:00'
    hh = int(match.group(1))
    mm = int(match.group(2))
    if hh < 0 or hh > 23 or mm < 0 or mm > 59:
        return '08:00'
    return f"{hh:02d}:{mm:02d}"


def _normalize_schedule_weekday(raw_text):
    text_val = (raw_text or '').strip()
    if not text_val.isdigit():
        return 0
    day = int(text_val)
    if day < 0 or day > 6:
        return 0
    return day


def _normalize_schedule_once_at(raw_date, raw_time):
    date_text = (raw_date or '').strip()
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_text):
        return None
    time_text = _normalize_schedule_time(raw_time)
    return f"{date_text} {time_text}"


def _default_user_email(user_obj):
    username = (getattr(user_obj, 'username', '') or '').strip()
    if not username:
        return ''
    if '@' in username:
        return username
    return f"{username}@tesla.com"


def _normalize_email_list_text(raw_text):
    raw = (raw_text or '').strip()
    if not raw:
        return ''

    normalized = []
    seen = set()
    for token in raw.replace(',', ';').split(';'):
        text_val = token.strip()
        if not text_val:
            continue
        if '@' not in text_val:
            text_val = f"{text_val}@tesla.com"
        key = text_val.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(text_val)
    return ';'.join(normalized)


def _parse_cylinder_ids_text(raw_text):
    raw = (raw_text or '').strip()
    if not raw:
        return []
    ids = []
    for piece in raw.split(','):
        txt = piece.strip()
        if txt.isdigit():
            ids.append(int(txt))
    return sorted(set(ids))


def _serialize_cylinder_ids(ids):
    unique_ids = sorted({int(i) for i in (ids or []) if str(i).isdigit()})
    return ','.join(str(i) for i in unique_ids)


def _default_scope_cylinders_for_user(user_obj):
    if user_obj is None:
        return []
    all_cyls = Cylinder.query.order_by(Cylinder.area.asc(), Cylinder.location.asc(), Cylinder.id.asc()).all()
    if getattr(user_obj, 'is_admin', False):
        return all_cyls

    team_name = (getattr(user_obj, 'team', '') or '').strip()
    if not team_name:
        return []
    return [
        c for c in all_cyls
        if ((c.area or '').strip() == team_name or (c.team or '').strip() == team_name)
    ]


def _resolve_rule_cylinders(rule):
    selected_ids = _parse_cylinder_ids_text(getattr(rule, 'cylinder_ids_text', '') or '')
    if not selected_ids and getattr(rule, 'cylinder_id', None):
        selected_ids = [int(rule.cylinder_id)]

    if selected_ids:
        cyls = Cylinder.query.filter(Cylinder.id.in_(selected_ids)).order_by(Cylinder.area.asc(), Cylinder.location.asc(), Cylinder.id.asc()).all()
        exists = {c.id for c in cyls}
        missing = [cid for cid in selected_ids if cid not in exists]
        if missing:
            selected_ids = [cid for cid in selected_ids if cid in exists]
            rule.cylinder_ids_text = _serialize_cylinder_ids(selected_ids)
            db.session.commit()
        return cyls

    owner = getattr(rule, 'owner', None)
    if owner is None and getattr(rule, 'owner_user_id', None):
        owner = User.query.get(rule.owner_user_id)
    return _default_scope_cylinders_for_user(owner)

@app.route('/emails')
@login_required
def emails():
    cylinders = Cylinder.query.order_by(Cylinder.area.asc(), Cylinder.location.asc(), Cylinder.id.asc()).all()
    _enrich_cylinders(cylinders)
    default_scope_cyls = _default_scope_cylinders_for_user(current_user)
    default_scope_ids = [c.id for c in default_scope_cyls]
    my_area = (getattr(current_user, 'team', '') or '').strip()

    cylinder_picker_rows = []
    for c in cylinders:
        area_text = (c.area or c.team or '未分配').strip() or '未分配'
        loc_text = (c.location or '-').strip() or '-'
        cylinder_picker_rows.append({
            'id': c.id,
            'area': area_text,
            'location': loc_text,
            'area_location': f"{area_text}-{loc_text}",
            'is_my_area': bool(my_area and area_text == my_area),
            'max_shake': _round_one(getattr(c, 'max_shake', 0.0)) or 0.0,
        })

    rules = EmailPushRule.query.order_by(EmailPushRule.id.desc()).all()

    rule_scope_meta = {}
    rule_selected_ids_map = {}
    for rule in rules:
        selected_ids = _parse_cylinder_ids_text(getattr(rule, 'cylinder_ids_text', '') or '')
        if not selected_ids and getattr(rule, 'cylinder_id', None):
            selected_ids = [int(rule.cylinder_id)]
        rule_selected_ids_map[rule.id] = selected_ids

        scope_cyls = _resolve_rule_cylinders(rule)
        scope_count = len(scope_cyls)
        preview_items = [f"{(c.area or c.team or '未分配')}-{(c.location or '-') }" for c in scope_cyls[:5]]
        preview_text = '；'.join(preview_items) if preview_items else '无'
        if scope_count > 5:
            preview_text += f" 等{scope_count}台"
        rule_scope_meta[rule.id] = {
            'count': scope_count,
            'preview': preview_text,
        }

    record_query = EmailPushRecord.query.join(EmailPushRule, EmailPushRecord.rule_id == EmailPushRule.id)
    if not getattr(current_user, 'is_admin', False):
        record_query = record_query.filter(EmailPushRule.owner_user_id == current_user.id)
    records = record_query.order_by(EmailPushRecord.push_date.desc()).limit(50).all()

    default_email = _default_user_email(current_user)

    return render_template(
        'emails.html',
        cylinders=cylinders,
        cylinder_picker_rows=cylinder_picker_rows,
        my_area=my_area,
        default_scope_ids=default_scope_ids,
        rule_scope_meta=rule_scope_meta,
        rule_selected_ids_map=rule_selected_ids_map,
        default_email=default_email,
        rules=rules,
        current_user_id=current_user.id,
        is_admin_user=bool(getattr(current_user, 'is_admin', False)),
        records=records,
        weekday_labels={0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    )

@app.route('/emails/rule/add', methods=['POST'])
@login_required
def add_email_rule():
    cylinder_ids_raw = request.form.getlist('cylinder_ids')
    cylinder_ids = []
    for item in cylinder_ids_raw:
        txt = (item or '').strip()
        if txt.isdigit():
            cylinder_ids.append(int(txt))
    cylinder_ids = sorted(set(cylinder_ids))

    if not cylinder_ids:
        cylinder_ids = [c.id for c in _default_scope_cylinders_for_user(current_user)]

    if cylinder_ids:
        existing_ids = {
            row[0] for row in db.session.query(Cylinder.id).filter(Cylinder.id.in_(cylinder_ids)).all()
        }
        cylinder_ids = [cid for cid in cylinder_ids if cid in existing_ids]

    if not cylinder_ids:
        flash('请至少选择1台适用气缸。')
        return redirect(url_for('emails'))

    target_email = _normalize_email_list_text(request.form.get('target_email'))
    cc_emails = _normalize_email_list_text(request.form.get('cc_emails'))

    condition_type = (request.form.get('condition_type') or '').strip().lower()
    if condition_type not in ('new_cycle', 'near_overdue'):
        flash('请选择且仅选择1个推送条件。')
        return redirect(url_for('emails'))

    condition_new_cycle = condition_type == 'new_cycle'
    condition_near_overdue = condition_type == 'near_overdue'

    schedule_type = _normalize_schedule_type(request.form.get('schedule_type'))
    schedule_time = _normalize_schedule_time(request.form.get('schedule_time'))
    schedule_weekday = _normalize_schedule_weekday(request.form.get('schedule_weekday'))
    schedule_once_at = None

    if not target_email:
        target_email = _default_user_email(current_user)
    if not target_email:
        flash('请填写收件人邮箱。')
        return redirect(url_for('emails'))

    if not cc_emails:
        cc_emails = target_email

    cond_parts = []
    if condition_new_cycle:
        cond_parts.append('新周期')
    if condition_near_overdue:
        cond_parts.append('快逾期')
    cond_text = ' + '.join(cond_parts)
    if schedule_type == 'weekly':
        schedule_text = f"每周{['一','二','三','四','五','六','日'][schedule_weekday]} {schedule_time}"
    elif schedule_type == 'once':
        schedule_text = '条件命中仅推送一次（再次命中再推送）'
    else:
        schedule_text = f"每日 {schedule_time}"
    subject = "按触发条件自动生成"
    body_template = f"自动规则：{cond_text}；触发计划：{schedule_text}；适用气缸数量：{len(cylinder_ids)}台。"

    selected_cylinder_id = cylinder_ids[0] if len(cylinder_ids) == 1 else None

    rule = EmailPushRule(
        owner_user_id=current_user.id,
        cylinder_id=selected_cylinder_id,
        cylinder_ids_text=_serialize_cylinder_ids(cylinder_ids),
        target_email=target_email,
        cc_emails=cc_emails,
        subject=subject,
        body_template=body_template,
        target_user=current_user.username,
        min_shake=0.0,
        frequency='once' if schedule_type == 'once' else ('weekly' if schedule_type == 'weekly' else 'daily'),
        trigger_mode='periodic',
        schedule_type=schedule_type,
        schedule_time=schedule_time,
        schedule_weekday=schedule_weekday,
        schedule_once_at=schedule_once_at,
        condition_new_cycle=condition_new_cycle,
        condition_near_overdue=condition_near_overdue,
        condition1_type=None,
        condition1_value=None,
        logic_12='and',
        condition2_type=None,
        condition2_value=None,
        logic_23='and',
        condition3_type=None,
        condition3_value=None
    )
    db.session.add(rule)
    db.session.commit()
    flash("邮件推送规则已添加", "success")
    return redirect(url_for('emails'))


@app.route('/emails/rule/edit/<int:rule_id>', methods=['POST'])
@login_required
def edit_email_rule(rule_id):
    rule = EmailPushRule.query.get_or_404(rule_id)
    if not _can_manage_email_rule(rule):
        flash('无权限编辑该规则。')
        return redirect(url_for('emails'))

    cylinder_ids_raw = request.form.getlist('cylinder_ids')
    cylinder_ids = []
    for item in cylinder_ids_raw:
        txt = (item or '').strip()
        if txt.isdigit():
            cylinder_ids.append(int(txt))
    cylinder_ids = sorted(set(cylinder_ids))

    if not cylinder_ids:
        flash('请至少选择1台适用气缸。')
        return redirect(url_for('emails'))

    existing_ids = {
        row[0] for row in db.session.query(Cylinder.id).filter(Cylinder.id.in_(cylinder_ids)).all()
    }
    cylinder_ids = [cid for cid in cylinder_ids if cid in existing_ids]
    if not cylinder_ids:
        flash('所选气缸无效，请重新选择。')
        return redirect(url_for('emails'))

    target_email = _normalize_email_list_text(request.form.get('target_email'))
    cc_emails = _normalize_email_list_text(request.form.get('cc_emails'))

    condition_type = (request.form.get('condition_type') or '').strip().lower()
    if condition_type not in ('new_cycle', 'near_overdue'):
        flash('请选择且仅选择1个推送条件。')
        return redirect(url_for('emails'))

    condition_new_cycle = condition_type == 'new_cycle'
    condition_near_overdue = condition_type == 'near_overdue'

    schedule_type = _normalize_schedule_type(request.form.get('schedule_type'))
    schedule_time = _normalize_schedule_time(request.form.get('schedule_time'))
    schedule_weekday = _normalize_schedule_weekday(request.form.get('schedule_weekday'))

    if not target_email:
        flash('请填写收件人邮箱。')
        return redirect(url_for('emails'))
    if not cc_emails:
        cc_emails = target_email

    selected_cylinder_id = cylinder_ids[0] if len(cylinder_ids) == 1 else None

    rule.cylinder_id = selected_cylinder_id
    rule.cylinder_ids_text = _serialize_cylinder_ids(cylinder_ids)
    rule.target_email = target_email
    rule.cc_emails = cc_emails
    rule.condition_new_cycle = condition_new_cycle
    rule.condition_near_overdue = condition_near_overdue
    rule.schedule_type = schedule_type
    rule.schedule_time = schedule_time
    rule.schedule_weekday = schedule_weekday
    rule.schedule_once_at = None
    rule.frequency = 'once' if schedule_type == 'once' else ('weekly' if schedule_type == 'weekly' else 'daily')
    rule.subject = '按触发条件自动生成'

    db.session.commit()
    flash('邮件推送规则已更新', 'success')
    return redirect(url_for('emails'))

@app.route('/emails/rule/delete/<int:rule_id>', methods=['POST'])
@login_required
def delete_email_rule(rule_id):
    rule = EmailPushRule.query.get_or_404(rule_id)
    if not _can_manage_email_rule(rule):
        flash('无权限删除该规则。')
        return redirect(url_for('emails'))

    # Delete related records first to avoid foreign key constraints
    EmailPushRecord.query.filter_by(rule_id=rule.id).delete()
    db.session.delete(rule)
    db.session.commit()
    flash("规则已删除", "success")
    return redirect(url_for('emails'))

@app.route('/emails/rule/test/<int:rule_id>', methods=['POST'])
@login_required
def test_email_rule(rule_id):
    from mailer import trigger_email_rule_test
    rule = EmailPushRule.query.get_or_404(rule_id)
    if not _can_manage_email_rule(rule):
        flash('无权限测试该规则。')
        return redirect(url_for('emails'))

    def async_send(flask_app, send_rule_id):
        with flask_app.app_context():
            trigger_email_rule_test(flask_app, send_rule_id)

    thread = threading.Thread(target=async_send, args=(app, rule.id), daemon=True)
    thread.start()

    flash("测试邮件发送任务已提交，请稍后检查邮箱或推送记录！", "success")
    return redirect(url_for('emails'))

from models import FrequencyRule

@app.route('/rules')
@login_required
def rules():
    all_rules = FrequencyRule.query.order_by(FrequencyRule.min_shake.asc()).all()
    return render_template('rules.html', rules=all_rules)

@app.route('/rules/add', methods=['POST'])
@login_required
def add_rule():
    try:
        min_shake = float(request.form.get('min_shake'))
        max_shake = float(request.form.get('max_shake'))
        frequency = request.form.get('frequency')
        
        rule = FrequencyRule(min_shake=min_shake, max_shake=max_shake, frequency=frequency)
        db.session.add(rule)
        db.session.commit()
        flash('频次规则添加成功！')
    except Exception as e:
        flash(f'添加失败: {str(e)}', 'danger')
    return redirect(url_for('rules'))

@app.route('/rules/delete/<int:id>', methods=['POST'])
@login_required
def delete_rule(id):
    rule = FrequencyRule.query.get_or_404(id)
    db.session.delete(rule)
    db.session.commit()
    flash('频次规则已删除。')
    return redirect(url_for('rules'))

# Start scheduler
def _start_scheduler_if_enabled():
    global scheduler

    if not app.config.get('RUN_SCHEDULER', True):
        app.logger.info('RUN_SCHEDULER=False, skip starting scheduler.')
        return

    if scheduler is not None and getattr(scheduler, 'running', False):
        return

    scheduler = BackgroundScheduler(timezone=app.config.get('SCHEDULER_TIMEZONE', 'Asia/Shanghai'))
    # Run every minute by default; can be tuned by env SCHEDULER_CRON_MINUTE.
    scheduler.add_job(
        func=check_overdue_tasks,
        args=[app, 'periodic'],
        trigger='cron',
        minute=app.config.get('SCHEDULER_CRON_MINUTE', '*'),
        id='periodic_overdue_check',
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()


if not app.config.get('APP_DEBUG', False) or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
    _start_scheduler_if_enabled()

if __name__ == '__main__':
    app.run(
        host=app.config.get('APP_HOST', '0.0.0.0'),
        port=app.config.get('APP_PORT', 5001),
        debug=app.config.get('APP_DEBUG', False)
    )
