with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

start_idx = next(i for i, l in enumerate(lines) if 'def add_cylinder():' in l)
end_idx = next(i for i, l in enumerate(lines) if 'def edit_cylinder' in l) - 2

new_body = '''def add_cylinder():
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
'''.splitlines(True)

new_lines = lines[:start_idx] + new_body + lines[end_idx:]

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print('App fixed successfully')
