from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, date

db = SQLAlchemy()

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False) # Plain text for simplicity/internal use, or hashed
    team = db.Column(db.String(50)) # 班组
    is_admin = db.Column(db.Boolean, default=False) # 管理员权限

class Cylinder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cylinder_code = db.Column(db.String(50), unique=True, nullable=False) # 气缸编号/代号
    area = db.Column(db.String(100)) # 区域
    location = db.Column(db.String(100)) # 安装工位/位置
    team = db.Column(db.String(50), default='通用') # 负责班组
    equipment = db.Column(db.String(100)) # 所属设备
    model_type = db.Column(db.String(100)) # 型号
    brand = db.Column(db.String(100)) # 气缸品牌
    installation_date = db.Column(db.Date, default=date.today) # 最近更换/安装日期
    frequency = db.Column(db.String(20), default='week') # 检查频次: day, week, biweek, month, quarter
    alert_threshold = db.Column(db.Float, default=5.0) # 警戒晃动量(mm)
    last_inspect_date = db.Column(db.Date, nullable=True) # 上次检查日期
    next_inspect_date = db.Column(db.Date, nullable=True) # 下次需检查日期
    status = db.Column(db.String(20), default='normal') # normal, overdue, replaced

class InspectRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cylinder_id = db.Column(db.Integer, db.ForeignKey('cylinder.id'), nullable=False)
    inspect_date = db.Column(db.DateTime, default=datetime.now)
    clamp_shake = db.Column(db.Float, default=0.0)
    open_shake = db.Column(db.Float, default=0.0)
    inspector = db.Column(db.String(50), nullable=False) # 检查人/班组
    notes = db.Column(db.String(200))
    cylinder = db.relationship('Cylinder', backref=db.backref('records', lazy=True, order_by='InspectRecord.inspect_date.desc()'))

class ReplacementRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cylinder_id = db.Column(db.Integer, db.ForeignKey('cylinder.id'), nullable=False)
    replace_date = db.Column(db.DateTime, default=datetime.now)
    clamp_shake = db.Column(db.Float, default=0.0)
    open_shake = db.Column(db.Float, default=0.0)
    reason = db.Column(db.String(200))
    replacer = db.Column(db.String(50))
    cylinder = db.relationship('Cylinder', backref=db.backref('replacements', lazy=True, order_by='ReplacementRecord.replace_date.desc()'))
class EmailPushRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cylinder_id = db.Column(db.Integer, db.ForeignKey('cylinder.id'), nullable=True)
    cylinder_ids_text = db.Column(db.Text, nullable=True)      # 适用气缸ID列表(逗号分隔)
    owner_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    target_email = db.Column(db.String(100), nullable=False)  # 接收者邮箱
    target_user = db.Column(db.String(50), nullable=True)     # 接收者称呼
    min_shake = db.Column(db.Float, default=0.0)              # 最小晃动量阈值
    frequency = db.Column(db.String(20), default='daily')     # 推送频次：daily, weekly, immediately
    trigger_mode = db.Column(db.String(20), default='periodic')  # periodic / immediate
    schedule_type = db.Column(db.String(20), default='daily')  # daily / weekly / once
    schedule_time = db.Column(db.String(5), default='08:00')   # HH:MM
    schedule_weekday = db.Column(db.Integer, default=0)        # 0-6, 周一到周日
    schedule_once_at = db.Column(db.String(16), nullable=True)  # YYYY-MM-DD HH:MM
    condition_new_cycle = db.Column(db.Boolean, default=True)  # 新周期产生
    condition_near_overdue = db.Column(db.Boolean, default=True)  # 快逾期提醒
    condition1_type = db.Column(db.String(40), nullable=True)
    condition1_value = db.Column(db.Float, nullable=True)
    logic_12 = db.Column(db.String(10), default='and')
    condition2_type = db.Column(db.String(40), nullable=True)
    condition2_value = db.Column(db.Float, nullable=True)
    logic_23 = db.Column(db.String(10), default='and')
    condition3_type = db.Column(db.String(40), nullable=True)
    condition3_value = db.Column(db.Float, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    
    cc_emails = db.Column(db.String(200), nullable=True)      # 抄送人
    subject = db.Column(db.String(200), nullable=True)        # 自定义主题
    body_template = db.Column(db.Text, nullable=True)         # 自定义带变量的模板
    
    cylinder = db.relationship('Cylinder', backref=db.backref('push_rules', lazy=True))
    owner = db.relationship('User', backref=db.backref('email_rules', lazy=True))

class EmailPushRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(db.Integer, db.ForeignKey('email_push_rule.id'), nullable=False)
    push_date = db.Column(db.DateTime, default=datetime.now)
    status = db.Column(db.String(20), default='success')      # success, failed
    content = db.Column(db.Text, nullable=True)
    rule = db.relationship('EmailPushRule', backref=db.backref('push_records', lazy=True, order_by='EmailPushRecord.push_date.desc()'))


class FrequencyRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    min_shake = db.Column(db.Float, nullable=False, default=0.0)
    max_shake = db.Column(db.Float, nullable=False, default=100.0)
    frequency = db.Column(db.String(20), nullable=False, default='week')


class SpecialTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    task_type = db.Column(db.String(30), nullable=False, default='custom')
    replace_mode = db.Column(db.String(30), nullable=True)
    period_cycle = db.Column(db.String(20), nullable=True)
    content = db.Column(db.Text, nullable=False)
    method = db.Column(db.Text, nullable=True)
    standard = db.Column(db.Text, nullable=True)
    task_image_path = db.Column(db.String(255), nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    creator = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_active = db.Column(db.Boolean, default=True)

    fields = db.relationship('TaskRecordField', backref='task', lazy=True, cascade='all, delete-orphan')
    assignments = db.relationship('TaskAssignment', backref='task', lazy=True, cascade='all, delete-orphan')


class TaskGuide(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False, default='任务说明')
    requirement = db.Column(db.Text, nullable=True)
    method = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(255), nullable=True)
    updated_by = db.Column(db.String(50), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)


class TaskRecordField(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('special_task.id'), nullable=False)
    field_key = db.Column(db.String(50), nullable=False)
    field_label = db.Column(db.String(100), nullable=False)
    field_type = db.Column(db.String(20), nullable=False, default='text')  # status, number, text
    required = db.Column(db.Boolean, default=False)
    sort_order = db.Column(db.Integer, default=0)


class TaskAssignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('special_task.id'), nullable=False)
    cylinder_id = db.Column(db.Integer, db.ForeignKey('cylinder.id'), nullable=False)
    cycle_key = db.Column(db.String(40), nullable=True)
    cycle_start = db.Column(db.Date, nullable=True)
    cycle_end = db.Column(db.Date, nullable=True)
    progress_status = db.Column(db.String(20), default='待实施')  # 待实施、完成、逾期、取消
    remarks = db.Column(db.Text, nullable=True)
    updated_by = db.Column(db.String(50), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    cylinder = db.relationship('Cylinder', backref=db.backref('task_assignments', lazy=True))
    values = db.relationship('TaskValue', backref='assignment', lazy=True, cascade='all, delete-orphan')


class TaskValue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('task_assignment.id'), nullable=False)
    field_key = db.Column(db.String(50), nullable=False)
    value_text = db.Column(db.Text, nullable=True)


class ChangePoint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cylinder_id = db.Column(db.Integer, db.ForeignKey('cylinder.id'), nullable=False)
    event_time = db.Column(db.DateTime, default=datetime.now, index=True)
    event_type = db.Column(db.String(30), nullable=False, default='manual')
    metric_name = db.Column(db.String(100), nullable=True)
    value_numeric = db.Column(db.Float, nullable=True)
    description = db.Column(db.Text, nullable=True)
    operator = db.Column(db.String(50), nullable=True)
    source_type = db.Column(db.String(30), nullable=True)
    source_ref = db.Column(db.String(80), nullable=True)
    event_key = db.Column(db.String(120), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    cylinder = db.relationship('Cylinder', backref=db.backref('change_points', lazy=True, order_by='ChangePoint.event_time.desc()'))
