import smtplib
from html import escape
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from config import Config
from models import db, Cylinder, InspectRecord, ReplacementRecord, User


def _split_email_list(raw_text):
    raw = (raw_text or '').strip()
    if not raw:
        return []

    results = []
    seen = set()
    for token in raw.replace(',', ';').split(';'):
        email = token.strip()
        if not email:
            continue
        if '@' not in email:
            email = f"{email}@tesla.com"
        key = email.lower()
        if key in seen:
            continue
        seen.add(key)
        results.append(email)
    return results


def send_tesla_internal_email(subject, html_body, to_list, cc_list=None, sender='biw_cylinder_alert@tesla.com'):
    if cc_list is None:
        cc_list = []

    message = MIMEMultipart()
    message['From'] = sender
    message['Subject'] = Header(subject, 'utf-8')
    message['To'] = ', '.join(to_list)

    if cc_list:
        message['Cc'] = ', '.join(cc_list)

    message.attach(MIMEText(html_body, 'html', 'utf-8'))
    all_receivers = to_list + cc_list

    try:
        with smtplib.SMTP(Config.MAIL_SERVER, port=Config.MAIL_PORT, timeout=10) as smtp_obj:
            if Config.MAIL_PASSWORD:
                if getattr(Config, 'MAIL_USE_TLS', True):
                    smtp_obj.starttls()
                smtp_obj.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            smtp_obj.sendmail(sender, all_receivers, message.as_string())
        print(f"[{subject}] 邮件发送成功！")
        return True, 'Success'
    except Exception as e:
        print(f"邮件发送失败，错误信息: {e}")
        return False, str(e)


def send_custom_email(app, subject, content, recipient):
    html_template = f"""<!DOCTYPE html>
<html>
<head>
<style>
body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; color: #333; }}
</style>
</head>
<body><p>{content}</p></body>
</html>"""
    return send_tesla_internal_email(
        subject=subject,
        html_body=html_template,
        to_list=[recipient],
        sender=Config.MAIL_USERNAME or 'biw_cylinder_alert@tesla.com'
    )


def _latest_max_shake(cylinder_id):
    latest_inspect = InspectRecord.query.filter_by(cylinder_id=cylinder_id).order_by(InspectRecord.inspect_date.desc(), InspectRecord.id.desc()).first()
    latest_replace = ReplacementRecord.query.filter_by(cylinder_id=cylinder_id).order_by(ReplacementRecord.replace_date.desc(), ReplacementRecord.id.desc()).first()

    inspect_time = latest_inspect.inspect_date if latest_inspect else None
    replace_time = latest_replace.replace_date if latest_replace else None

    if latest_inspect and (not replace_time or (inspect_time and inspect_time >= replace_time)):
        return max(latest_inspect.open_shake or 0.0, latest_inspect.clamp_shake or 0.0)
    if latest_replace:
        return max(latest_replace.open_shake or 0.0, latest_replace.clamp_shake or 0.0)
    return 0.0


def _parse_cylinder_ids_text(raw_text):
    raw = (raw_text or '').strip()
    if not raw:
        return []
    values = []
    for piece in raw.split(','):
        txt = piece.strip()
        if txt.isdigit():
            values.append(int(txt))
    return sorted(set(values))


def _lead_days_by_frequency(freq):
    f = (freq or '').strip().lower()
    if f == 'week':
        return 1
    if f == 'biweek':
        return 3
    if f in ('month', 'quarter', 'halfyear'):
        return 7
    return 1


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


def _first_record_anchor_day(cyl, today_val):
    first_record = InspectRecord.query.filter_by(cylinder_id=cyl.id).order_by(InspectRecord.inspect_date.asc(), InspectRecord.id.asc()).first()
    if first_record is not None and hasattr(first_record.inspect_date, 'date'):
        return first_record.inspect_date.date()
    if getattr(cyl, 'installation_date', None):
        return cyl.installation_date
    return today_val


def _is_new_cycle_today(cyl, today_val):
    anchor_day = _first_record_anchor_day(cyl, today_val)
    cycle_start, _ = _cycle_window_by_frequency((cyl.frequency or 'week').strip().lower(), today_val, anchor_day)
    return cycle_start == today_val


def _collect_rule_cylinders(rule, all_cyls):
    selected_ids = _parse_cylinder_ids_text(getattr(rule, 'cylinder_ids_text', '') or '')
    if not selected_ids and getattr(rule, 'cylinder_id', None):
        selected_ids = [int(rule.cylinder_id)]

    if selected_ids:
        selected_set = set(selected_ids)
        return [c for c in all_cyls if c.id in selected_set]

    owner = getattr(rule, 'owner', None)
    if owner is None and getattr(rule, 'owner_user_id', None):
        owner = User.query.get(rule.owner_user_id)

    if owner is None:
        return all_cyls

    if getattr(owner, 'is_admin', False):
        return all_cyls

    owner_team = (getattr(owner, 'team', '') or '').strip()
    if owner_team in ('管理组', 'ALL'):
        return all_cyls

    if not owner_team:
        return []

    return [
        c for c in all_cyls
        if ((c.area or '').strip() == owner_team or (c.team or '').strip() == owner_team)
    ]


def _format_cyl_table(cyl_list, today_val, mode):
    if not cyl_list:
        return "<p style='color:#16a34a;'>暂无</p>"

    freq_map = {
        'day': '每日',
        'daily': '每日',
        'week': '每周',
        'weekly': '每周',
        'biweek': '双周',
        'month': '每月',
        'quarter': '季度',
        'halfyear': '半年'
    }

    lines = [
        "<table class='alert-table'>",
        "<thead><tr>",
        "<th>序号</th>",
        "<th>区域</th>",
        "<th>工位</th>",
        "<th>型号</th>",
        "<th>当前最大晃动量</th>",
        "<th>检查频次</th>",
        "<th>截止日期</th>",
        "</tr></thead>",
        "<tbody>"
    ]

    for idx, cyl in enumerate(cyl_list, start=1):
        area_text = (cyl.area or cyl.team or '未分配').strip() or '未分配'
        location_text = (cyl.location or '-').strip() or '-'
        model_text = (cyl.model_type or '-').strip() or '-'
        max_shake = round(_latest_max_shake(cyl.id), 1)
        freq_raw = (cyl.frequency or '').strip().lower()
        freq_text = freq_map.get(freq_raw, cyl.frequency or '-')
        due_day = getattr(cyl, 'next_inspect_date', None)
        due_text = due_day.strftime('%Y-%m-%d') if due_day else '-'

        lines.append(
            "<tr>"
            f"<td>{idx}</td>"
            f"<td>{escape(area_text)}</td>"
            f"<td>{escape(location_text)}</td>"
            f"<td>{escape(model_text)}</td>"
            f"<td>{max_shake:.1f}</td>"
            f"<td>{escape(str(freq_text))}</td>"
            f"<td>{escape(due_text)}</td>"
            "</tr>"
        )

    lines.append("</tbody></table>")
    return ''.join(lines)


def _condition_labels(rule):
    labels = []
    if bool(getattr(rule, 'condition_new_cycle', True)):
        labels.append('新周期')
    if bool(getattr(rule, 'condition_near_overdue', True)):
        labels.append('快逾期')
    return labels


def _schedule_text(rule):
    schedule_type = (getattr(rule, 'schedule_type', '') or '').strip().lower()
    schedule_time = (getattr(rule, 'schedule_time', '') or '08:00').strip() or '08:00'
    if schedule_type == 'once':
        return '条件命中仅推送一次（再次命中再推送）'
    if schedule_type == 'weekly':
        weekday = int(getattr(rule, 'schedule_weekday', 0) or 0)
        weekday = weekday if 0 <= weekday <= 6 else 0
        return f"每周{['一', '二', '三', '四', '五', '六', '日'][weekday]} {schedule_time}"
    return f"每日 {schedule_time}"


def _tasks_page_url():
    base = (getattr(Config, 'APP_BASE_URL', '') or '').strip().rstrip('/')
    if not base:
        return '/tasks'
    return f"{base}/tasks"


def _auto_subject(rule, today_val, new_cycle_cyls, near_overdue_cyls):
    cond_text = ' + '.join(_condition_labels(rule)) or '提醒'
    total_hit = len({c.id for c in (new_cycle_cyls + near_overdue_cyls)})
    return f"【邮件推送】{today_val.strftime('%Y-%m-%d')} {cond_text}：命中 {total_hit} 台"


def _subject_by_condition(condition_key):
    if condition_key == 'new_cycle':
        return '【翻转缸】晃动量检查新任务提醒'
    if condition_key == 'near_overdue':
        return '【翻转缸】晃动量检查逾期提醒'
    return '【翻转缸】晃动量检查提醒'


def _condition_label(condition_key):
    if condition_key == 'new_cycle':
        return '新周期产生'
    if condition_key == 'near_overdue':
        return '任务快逾期'
    return '提醒'


def _auto_html_body(rule, today_val, new_cycle_cyls, near_overdue_cyls):
    new_cycle_table = _format_cyl_table(new_cycle_cyls, today_val, 'new_cycle')
    near_overdue_table = _format_cyl_table(near_overdue_cyls, today_val, 'near_overdue')
    schedule_line = _schedule_text(rule)
    total_hit = len({c.id for c in (new_cycle_cyls + near_overdue_cyls)})
    tasks_url = _tasks_page_url()

    sections = []
    if bool(getattr(rule, 'condition_new_cycle', True)):
        sections.append("""
        <h3 style='margin:14px 0 6px 0;'>条件1：新周期产生</h3>
        {new_cycle_table}
        """.format(new_cycle_table=new_cycle_table))
    if bool(getattr(rule, 'condition_near_overdue', True)):
        sections.append("""
        <h3 style='margin:14px 0 6px 0;'>条件2：任务快逾期</h3>
        <div style='font-size:12px;color:#64748b;margin-bottom:6px;'>提前规则：周频次提前1天；双周提前3天；月及以上提前7天。</div>
        {near_overdue_table}
        """.format(near_overdue_table=near_overdue_table))

    detail_html = ''.join(sections) if sections else "<p>未配置有效条件。</p>"

    return f"""<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; color: #333; line-height: 1.6; }}
        .summary {{ border: 1px solid #e2e8f0; background: #f8fafc; border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 13px; color: #334155; }}
        .meta {{ color: #475569; font-size: 12px; margin-bottom: 2px; }}
        table.alert-table {{ border-collapse: collapse; width: auto; max-width: 100%; table-layout: auto; margin-top: 6px; margin-bottom: 12px; border: 1px solid #d1d5db; }}
        table.alert-table th, table.alert-table td {{ border: 1px solid #d1d5db; padding: 6px 8px; text-align: center; font-size: 11px; }}
        table.alert-table th {{ background-color: #f1f5f9; color: #334155; font-weight: bold; }}
        .footer {{ margin-top: 16px; font-size: 12px; color: #888; border-top: 1px solid #eee; padding-top: 8px; }}
    </style>
</head>
<body>
    <h2 style='margin:0 0 10px 0;'>邮件推送提醒</h2>
    <div class='summary'>
        <div><strong>命中气缸：</strong>{total_hit} 台</div>
        <div class='meta'>日期：{today_val.strftime('%Y-%m-%d')}</div>
        <div class='meta'>触发计划：{schedule_line}</div>
    </div>
    {detail_html}
    <div style='margin-top:10px; font-size:12px; color:#334155;'>
        任务处理入口：<a href='{tasks_url}' style='color:#2563eb; text-decoration:underline;'>{tasks_url}</a>
    </div>
    <div class='footer'>此邮件由【翻转气缸监测系统】自动发送，请勿直接回复。</div>
</body>
</html>"""


def _auto_html_body_by_condition(rule, today_val, condition_key, condition_cyls):
    schedule_line = _schedule_text(rule)
    total_hit = len({c.id for c in condition_cyls})
    tasks_url = _tasks_page_url()

    if condition_key == 'near_overdue':
        tip_line = '提前规则：周频次提前1天；双周提前3天；月及以上提前7天。'
        table_html = _format_cyl_table(condition_cyls, today_val, 'near_overdue')
    else:
        tip_line = '以下为进入新检查周期的气缸，请按周期要求安排检查。'
        table_html = _format_cyl_table(condition_cyls, today_val, 'new_cycle')

    return f"""<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; color: #333; line-height: 1.6; }}
        .summary {{ border: 1px solid #e2e8f0; background: #f8fafc; border-radius: 8px; padding: 10px 12px; margin-bottom: 12px; font-size: 13px; color: #334155; }}
        .meta {{ color: #475569; font-size: 12px; margin-bottom: 2px; }}
        .tip {{ color: #334155; font-size: 12px; margin-bottom: 8px; }}
        table.alert-table {{ border-collapse: collapse; width: auto; max-width: 100%; table-layout: auto; margin-top: 4px; margin-bottom: 8px; border: 1px solid #d1d5db; }}
        table.alert-table th, table.alert-table td {{ border: 1px solid #d1d5db; padding: 6px 8px; text-align: center; font-size: 11px; }}
        table.alert-table th {{ background-color: #f1f5f9; color: #334155; font-weight: bold; }}
        .footer {{ margin-top: 16px; font-size: 12px; color: #888; border-top: 1px solid #eee; padding-top: 8px; }}
    </style>
</head>
<body>
    <h2 style='margin:0 0 10px 0;'>{_subject_by_condition(condition_key)}</h2>
    <div class='summary'>
        <div><strong>触发条件：</strong>{_condition_label(condition_key)}</div>
        <div><strong>命中气缸：</strong>{total_hit} 台</div>
        <div class='meta'>日期：{today_val.strftime('%Y-%m-%d')}</div>
        <div class='meta'>触发计划：{schedule_line}</div>
    </div>
    <div class='tip'>{tip_line}</div>
    {table_html}
    <div style='margin-top:10px; font-size:12px; color:#334155;'>
        任务处理入口：<a href='{tasks_url}' style='color:#2563eb; text-decoration:underline;'>{tasks_url}</a>
    </div>
    <div class='footer'>此邮件由【翻转气缸监测系统】自动发送，请勿直接回复。</div>
</body>
</html>"""


def _rule_trigger_key(rule, today_val, condition_key):
    schedule_type = (getattr(rule, 'schedule_type', '') or 'daily').strip().lower()
    schedule_time = (getattr(rule, 'schedule_time', '') or '08:00').strip() or '08:00'
    weekday = int(getattr(rule, 'schedule_weekday', 0) or 0)
    once_at = (getattr(rule, 'schedule_once_at', '') or '').strip()
    return f"trigger:{today_val.isoformat()}:{schedule_type}:{schedule_time}:{weekday}:{once_at}:{condition_key}"


def _already_sent_trigger(rule_id, trigger_key):
    from models import EmailPushRecord
    rec = EmailPushRecord.query.filter_by(rule_id=rule_id, status='success') \
        .filter(EmailPushRecord.content.ilike(f"%[{trigger_key}]%")) \
        .first()
    return rec is not None


def _condition_edge_key(condition_key, cyl, today_val):
    if condition_key == 'new_cycle':
        anchor_day = _first_record_anchor_day(cyl, today_val)
        cycle_start, _ = _cycle_window_by_frequency((cyl.frequency or 'week').strip().lower(), today_val, anchor_day)
        marker = cycle_start.isoformat()
    elif condition_key == 'near_overdue':
        due_day = getattr(cyl, 'next_inspect_date', None)
        marker = due_day.isoformat() if due_day else today_val.isoformat()
    else:
        marker = today_val.isoformat()
    return f"edge:{condition_key}:cyl:{cyl.id}:marker:{marker}"


def _filter_unsent_condition_hits(rule_id, condition_key, cyl_list, today_val):
    unsent_cyls = []
    edge_keys = []
    for cyl in cyl_list:
        edge_key = _condition_edge_key(condition_key, cyl, today_val)
        if _already_sent_trigger(rule_id, edge_key):
            continue
        unsent_cyls.append(cyl)
        edge_keys.append(edge_key)
    return unsent_cyls, edge_keys


def _should_run_on_schedule(rule, now_dt, mode_filter, ignore_schedule):
    if ignore_schedule:
        return True

    if mode_filter == 'immediate':
        return False

    schedule_type = (getattr(rule, 'schedule_type', '') or '').strip().lower()
    if schedule_type not in ('daily', 'weekly', 'once'):
        schedule_type = 'daily'

    target_time = (getattr(rule, 'schedule_time', '') or '08:00').strip() or '08:00'
    now_text = now_dt.strftime('%H:%M')

    if schedule_type == 'once':
        return True

    if now_text != target_time:
        return False

    if schedule_type == 'weekly':
        target_weekday = int(getattr(rule, 'schedule_weekday', 0) or 0)
        if target_weekday < 0 or target_weekday > 6:
            target_weekday = 0
        if now_dt.weekday() != target_weekday:
            return False

    return True


def check_overdue_tasks(app, mode_filter=None, only_rule_id=None, ignore_schedule=False, test_mode=False):
    with app.app_context():
        from models import EmailPushRule, EmailPushRecord

        today_val = date.today()
        now_dt = datetime.now()

        all_cyls = Cylinder.query.order_by(Cylinder.id.asc()).all()
        if only_rule_id is not None:
            rules = EmailPushRule.query.filter_by(id=only_rule_id, is_active=True).all()
        else:
            rules = EmailPushRule.query.filter_by(is_active=True).all()

        if not rules:
            return

        for rule in rules:
            if not _should_run_on_schedule(rule, now_dt, mode_filter, ignore_schedule):
                continue

            target_cyls = _collect_rule_cylinders(rule, all_cyls)
            if not target_cyls:
                continue

            hit_new_cycle = []
            hit_near_overdue = []

            enable_new_cycle = bool(getattr(rule, 'condition_new_cycle', True))
            enable_near_overdue = bool(getattr(rule, 'condition_near_overdue', True))

            for cyl in target_cyls:
                if enable_new_cycle and _is_new_cycle_today(cyl, today_val):
                    hit_new_cycle.append(cyl)

                if enable_near_overdue:
                    due_day = getattr(cyl, 'next_inspect_date', None)
                    if due_day:
                        left_days = (due_day - today_val).days
                        lead_days = _lead_days_by_frequency(cyl.frequency)
                        if 0 <= left_days <= lead_days:
                            hit_near_overdue.append(cyl)

            condition_mail_items = []
            if enable_new_cycle:
                send_list = target_cyls if test_mode else hit_new_cycle
                if send_list:
                    condition_mail_items.append(('new_cycle', send_list))
            if enable_near_overdue:
                send_list = target_cyls if test_mode else hit_near_overdue
                if send_list:
                    condition_mail_items.append(('near_overdue', send_list))

            if not condition_mail_items:
                continue

            to_list = _split_email_list(getattr(rule, 'target_email', '') or '')
            cc_list = _split_email_list(getattr(rule, 'cc_emails', '') or '')
            if not to_list:
                continue

            for condition_key, condition_cyls in condition_mail_items:
                send_cyls = condition_cyls
                edge_keys = []
                if not test_mode:
                    send_cyls, edge_keys = _filter_unsent_condition_hits(rule.id, condition_key, condition_cyls, today_val)
                    if not send_cyls:
                        continue

                subject = _subject_by_condition(condition_key)
                html_body = _auto_html_body_by_condition(rule, today_val, condition_key, send_cyls)
                trigger_key = _rule_trigger_key(rule, today_val, condition_key)

                success, msg = send_tesla_internal_email(
                    subject=subject,
                    html_body=html_body,
                    to_list=to_list,
                    cc_list=cc_list,
                    sender=Config.MAIL_USERNAME or 'biw_cylinder_alert@tesla.com'
                )

                count_total = len({c.id for c in send_cyls})
                label = _condition_label(condition_key)
                edge_text = ''.join(f"[{key}]" for key in edge_keys)
                summary = f"[{trigger_key}]{edge_text} 自动推送({label}): {'成功' if success else f'失败({msg})'}；命中气缸{count_total}台"
                if test_mode:
                    summary = f"[{trigger_key}] 测试推送({label}): {'成功' if success else f'失败({msg})'}；命中气缸{count_total}台"
                db.session.add(EmailPushRecord(rule_id=rule.id, status='success' if success else 'failed', content=summary))

        db.session.commit()


def trigger_email_rule_test(app, rule_id):
    check_overdue_tasks(app, only_rule_id=rule_id, ignore_schedule=True, test_mode=True)
