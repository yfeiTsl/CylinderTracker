import re

with open('templates/cylinders.html', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. table small
text = text.replace('class="table table-striped table-hover text-center', 'class="table table-striped table-hover text-center small')

# 2. Add Export button && Remove Batch Update button
# Remove Batch update button first
text = re.sub(r'<button class="btn btn-warning[^>]*>.*?批量修改.*?</button>', '', text, flags=re.DOTALL)
# Add Export Button next to Import Data
export_btn = '<a href="{{ url_for(\'export_cylinders\') }}" class="btn btn-success me-2"><i class="fas fa-file-excel"></i> 导出Excel</a>\n                        '
text = text.replace('<button class="btn btn-primary me-2" data-bs-toggle="modal" data-bs-target="#importModal">', export_btn + '<button class="btn btn-primary me-2" data-bs-toggle="modal" data-bs-target="#importModal">')

# 3. Table Column Reorder
# headers: 序号-区域-工位-气缸型号-所属设备-品牌-操作
new_thead = '''
                    <thead class="table-light">
                        <tr>
                            <th>序号</th>
                            <th>区域</th>
                            <th>工位</th>
                            <th>气缸型号</th>
                            <th>所属设备</th>
                            <th>品牌</th>
                            <th>操作</th>
                        </tr>
                    </thead>
'''
text = re.sub(r'<thead.*?</thead>', new_thead.strip(), text, flags=re.DOTALL)

# Table rows
new_tds = '''
                            <td>{{ loop.index }}</td>
                            <td>{{ cylinder.area or cylinder.team or '未分配' }}</td>
                            <td>{{ cylinder.location }}</td>
                            <td>{{ cylinder.model_type or cylinder.cylinder_code }}</td>
                            <td>{{ cylinder.equipment or '-' }}</td>
                            <td>{{ cylinder.brand or '-' }}</td>
                            <td>
                                <button class="btn btn-sm btn-outline-primary" onclick="editCylinder({{ cylinder.id }})">编辑</button>
                                <button class="btn btn-sm btn-outline-danger" onclick="deleteCylinder({{ cylinder.id }})">删除</button>
                            </td>
'''
text = re.sub(r'<tr>\s*<td>{{ loop\.index }}.*?(?=\s*</tr>)', '<tr>' + new_tds, text, flags=re.DOTALL)

# 4. Modals - remove code and check_frequency + update area to select dropdown
# The dropdown for "区域": "2.1门区", "2.1底板", "2.1主线一", "2.1主线二", "2.2门区", "2.2底板", "2.2主线一", "2.2主线二"
area_options = '''
                                <select class="form-select" id="{prefix}Area" name="area" required>
                                    <option value="" disabled selected>选择区域</option>
                                    <option value="2.1门区">2.1门区</option>
                                    <option value="2.1底板">2.1底板</option>
                                    <option value="2.1主线一">2.1主线一</option>
                                    <option value="2.1主线二">2.1主线二</option>
                                    <option value="2.2门区">2.2门区</option>
                                    <option value="2.2底板">2.2底板</option>
                                    <option value="2.2主线一">2.2主线一</option>
                                    <option value="2.2主线二">2.2主线二</option>
                                </select>
'''

def replace_area(modal_id, prefix):
    global text
    # Replace area text input
    text = re.sub(
        fr'<input type="text" class="form-control" id="{prefix}Area" name="area" required>', 
        area_options.format(prefix=prefix).strip(), 
        text
    )
    # Remove cylinder code
    text = re.sub(fr'<div class="mb-3">.*?id="{prefix}Code".*?</div>', '', text, flags=re.DOTALL)
    # Remove check_frequency (wait, if it exists)
    text = re.sub(fr'<div class="mb-3">.*?id="{prefix}CheckFrequency".*?</div>', '', text, flags=re.DOTALL)

replace_area('addModal', 'add')
replace_area('editModal', 'edit')

# Wait, the addModal might not have the exact signature. Let's do it by regex.
# Let's write the string back
with open('templates/cylinders.html', 'w', encoding='utf-8') as f:
    f.write(text)
print("Updated cylinders.html")
