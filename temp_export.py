import io
import pandas as pd
from flask import make_response

app_export_code = '''
@app.route('/cylinder/export')
@login_required
def export_cylinders():
    cyls = Cylinder.query.all()
    data = []
    for i, c in enumerate(cyls, 1):
        data.append({
            '序号': i,
            '区域': c.area or c.team or '未分配',
            '工位': c.location,
            '气缸型号': c.model_type or c.cylinder_code,
            '所属设备': c.equipment or '-',
            '品牌': c.brand or '-'
        })
    df = pd.DataFrame(data)
    out = io.BytesIO()
    df.to_excel(out, index=False, engine='openpyxl')
    response = make_response(out.getvalue())
    response.headers['Content-Disposition'] = 'attachment; filename=Cylinders.xlsx'
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return response

'''

with open('app.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
text = re.sub(r'(\n@app\.route\(''/import'')', '\n' + app_export_code + r'\1', text, count=1)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(text)
print('Export route added')
