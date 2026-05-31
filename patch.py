import re

with open('templates/cylinders.html', 'r', encoding='utf-8') as f:
    text = f.read()

# I want to rewrite the add and edit modal bodies.
# The user wants "责任区域改成下拉选择" that means "Area". "2.1门区" "2.1底板" "2.1主线一" "2.1主线二" "2.2门区" "2.2底板" "2.2主线一" "2.2主线二"
# Also remove code and check_frequency if they exist.

area_options = '''<select class="form-select" id="{prefix}Area" name="area" required>
            <option value="" disabled selected>选择区域</option>
            <option value="2.1门区">2.1门区</option>
            <option value="2.1底板">2.1底板</option>
            <option value="2.1主线一">2.1主线一</option>
            <option value="2.1主线二">2.1主线二</option>
            <option value="2.2门区">2.2门区</option>
            <option value="2.2底板">2.2底板</option>
            <option value="2.2主线一">2.2主线一</option>
            <option value="2.2主线二">2.2主线二</option>
          </select>'''

# Let's clean up the whole <div class="modal-body"> of addModal and editModal
# and inject our new fields.

def rebuild_body(prefix):
    return f'''      <div class="modal-body">
        <div class="mb-3">
          <label class="form-label">责任区域 (Area)</label>
          {area_options.format(prefix=prefix)}
        </div>
        <div class="mb-3">
          <label class="form-label">工位 (Location)</label>
          <input type="text" class="form-control" id="{prefix}Location" name="location" required>
        </div>
        <div class="mb-3">
          <label class="form-label">气缸型号 (Model Type)</label>
          <input type="text" class="form-control" id="{prefix}ModelType" name="model_type" required>
        </div>
        <div class="mb-3">
          <label class="form-label">所属设备 (Equipment)</label>
          <input type="text" class="form-control" id="{prefix}Equipment" name="equipment">
        </div>
        <div class="mb-3">
          <label class="form-label">品牌 (Brand)</label>
          <input type="text" class="form-control" id="{prefix}Brand" name="brand">
        </div>
      </div>'''

text = re.sub(r'(<div class="modal fade" id="addModal".*?<form id="addCylinderForm">).*?(<div class="modal-footer">)', 
              lambda m: m.group(1) + '\n' + rebuild_body('add') + '\n' + m.group(2), text, flags=re.DOTALL)

text = re.sub(r'(<div class="modal fade" id="editModal".*?<form id="editCylinderForm">).*?(<div class="modal-footer">)', 
              lambda m: m.group(1) + '\n' + rebuild_body('edit') + '\n' + m.group(2), text, flags=re.DOTALL)

with open('templates/cylinders.html', 'w', encoding='utf-8') as f:
    f.write(text)
print("Forms rebuilt.")
