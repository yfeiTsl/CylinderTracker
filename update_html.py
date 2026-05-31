import re

with open('templates/cylinders.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Replace Add Modal Body
add_body_start = html.find('id="addModal"')
add_body_idx = html.find('class="modal-body"', add_body_start) - 11
add_footer_idx = html.find('class="modal-footer"', add_body_idx) - 12

new_add_body = '''<div class="modal-body">
            <div class="row">
                <div class="col-md-6 mb-3">
                    <label>气缸型号</label>
                    <input type="text" name="model_type" class="form-control">
                </div>
                <div class="col-md-6 mb-3">
                    <label>责任区域</label>
                    <select name="area" class="form-select">
                        <option value="">请选择</option>
                        <option value="2.1门区">2.1门区</option>
                        <option value="2.1底板">2.1底板</option>
                        <option value="2.1主线一">2.1主线一</option>
                        <option value="2.1主线二">2.1主线二</option>
                        <option value="2.2门区">2.2门区</option>
                        <option value="2.2底板">2.2底板</option>
                        <option value="2.2主线一">2.2主线一</option>
                        <option value="2.2主线二">2.2主线二</option>
                    </select>
                </div>
                <div class="col-md-6 mb-3">
                    <label>安装工位</label>
                    <input type="text" name="location" class="form-control" required>
                </div>
                <div class="col-md-6 mb-3">
                    <label>气缸品牌</label>
                    <input type="text" name="brand" class="form-control">
                </div>
                <div class="col-md-6 mb-3">
                    <label>所属设备</label>
                    <input type="text" name="equipment" class="form-control">
                </div>
            </div>
          </div>
          '''

html = html[:add_body_idx] + new_add_body + html[add_footer_idx:]

# Replace Edit Modal Body
edit_body_start = html.find('id="editModal"')
edit_area_idx = html.find('id="edit_area"', edit_body_start)
edit_area_start = html.rfind('<div class="col-md-6 mb-3">', edit_body_start, edit_area_idx)
edit_area_end = html.find('</div>', edit_area_idx) + 6

new_edit_area = '''<div class="col-md-6 mb-3">
                    <label>责任区域</label>
                    <select name="area" id="edit_area" class="form-select">
                        <option value="">请选择</option>
                        <option value="2.1门区">2.1门区</option>
                        <option value="2.1底板">2.1底板</option>
                        <option value="2.1主线一">2.1主线一</option>
                        <option value="2.1主线二">2.1主线二</option>
                        <option value="2.2门区">2.2门区</option>
                        <option value="2.2底板">2.2底板</option>
                        <option value="2.2主线一">2.2主线一</option>
                        <option value="2.2主线二">2.2主线二</option>
                    </select>
                </div>'''

html = html[:edit_area_start] + new_edit_area + html[edit_area_end:]

with open('templates/cylinders.html', 'w', encoding='utf-8') as f:
    f.write(html)
