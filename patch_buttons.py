import re
text = open('templates/cylinders.html', encoding='utf-8').read()

old_btns = r'<button class="btn btn-sm btn-outline-primary" onclick="editCylinder({{ cylinder.id }})">编辑</button>'
new_btns = r'''<button type="button" class="btn btn-sm btn-outline-primary" 
    data-bs-toggle="modal" 
    data-bs-target="#editModal"
    data-cyl-id="{{ cylinder.id }}"
    data-cyl-loc="{{ cylinder.location }}"
    data-cyl-model="{{ cylinder.model_type or cylinder.cylinder_code or '' }}"
    data-cyl-area="{{ cylinder.area or cylinder.team or '' }}"
    data-cyl-brand="{{ cylinder.brand or '' }}"
    data-cyl-equip="{{ cylinder.equipment or '' }}"
>编辑</button>'''

text = text.replace(old_btns, new_btns)

old_delete = r'<button class="btn btn-sm btn-outline-danger" onclick="deleteCylinder({{ cylinder.id }})">删除</button>'
new_delete = r'<a href="{{ url_for(\'delete_cylinder\', id=cylinder.id) }}" class="btn btn-sm btn-outline-danger" onclick="return confirm(\'确定删除该台账吗？\')">删除</a>'

text = text.replace(old_delete, new_delete)

with open('templates/cylinders.html', 'w', encoding='utf-8') as f:
    f.write(text)
print("Buttons updated properly.")
