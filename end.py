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
if not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
    scheduler = BackgroundScheduler()
    # Run email alert job daily at 08:00 AM
    scheduler.add_job(func=check_overdue_tasks, args=[app], trigger="cron", hour=8, minute=0)
    scheduler.start()

if __name__ == '__main__':
    app.run(debug=True, port=5001)
