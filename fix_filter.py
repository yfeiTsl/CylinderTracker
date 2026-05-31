import re

html_path = r'c:\Users\yfei\Desktop\CylinderTracker\templates\cylinders.html'
with open(html_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update filter HTML template
old_filter_html = """
        <div class="row g-3">
            <div class="col-md-4">
                <div class="input-group border bg-white rounded-3 shadow-sm" style="overflow: hidden;">
                    <span class="input-group-text bg-white border-0 text-muted border-end-0"><i class="bi bi-search"></i></span>
                    <input type="text" id="searchInput" class="form-control border-0" placeholder="搜索型号/工位/区域/设备..." onkeyup="filterTable()">
                </div>
            </div>
            <div class="col-md-3">
                <select id="teamFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">👥 所有区域</option>
                </select>
            </div>
            <div class="col-md-3">
                <select id="brandFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">🔖 所有品牌</option>
                </select>
            </div>
            <div class="col-md-2 d-flex">
                <button class="btn btn-outline-secondary shadow-sm text-nowrap me-2 flex-grow-1" onclick="resetFilters()">重置</button>
                <button class="btn btn-warning shadow-sm text-nowrap flex-grow-1 fw-bold text-white" onclick="openBatchUpdateModal()"><i class="bi bi-pencil-square me-1"></i>批量修改</button>
            </div>
        </div>
"""

new_filter_html = """
        <div class="row g-2">
            <div class="col-md-3">
                <div class="input-group border bg-white rounded-3 shadow-sm" style="overflow: hidden;">
                    <span class="input-group-text bg-white border-0 text-muted border-end-0"><i class="bi bi-search"></i></span>
                    <input type="text" id="searchInput" class="form-control border-0" placeholder="模糊搜索..." onkeyup="filterTable()">
                </div>
            </div>
            <div class="col-md-2">
                <select id="teamFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">👥 所有区域</option>
                </select>
            </div>
            <div class="col-md-2">
                <select id="brandFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">🔖 所有品牌</option>
                </select>
            </div>
            <div class="col-md-2">
                <select id="equipFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">⚙️ 所有设备</option>
                </select>
            </div>
            <div class="col-md-3">
                <select id="locPrefixFilter" class="form-select shadow-sm border-0" onchange="filterTable()">
                    <option value="">📍 所有工位</option>
                </select>
            </div>
            <div class="col-12 d-flex justify-content-end mt-2">
                <button class="btn btn-outline-secondary shadow-sm text-nowrap me-2" onclick="resetFilters()">重置</button>
                <button class="btn btn-warning shadow-sm text-nowrap fw-bold text-white px-4" onclick="openBatchUpdateModal()"><i class="bi bi-pencil-square me-1"></i>批量修改</button>
            </div>
        </div>
"""

content = content.replace(old_filter_html.strip(), new_filter_html.strip())

# 2. Fix the label edit mode bug
content = re.sub(r'<label>所属设\ufffd?\?</label>', '<label>所属设备</label>', content)

# 3. Completely replace the <script> block for the newly required logical functions
script_pattern = r'<script>.*?</script>'

new_script = """
<script>
function toggleAll(source) {
    const checkboxes = document.querySelectorAll('.item-check');
    checkboxes.forEach(cb => cb.checked = source.checked);
}

function submitBatchDelete() {
    const selected = document.querySelectorAll('.item-check:checked');
    if (selected.length === 0) {
        alert('请先勾选要删除的记录！');
        return;
    }
    if (confirm('确定要删除选中的 ' + selected.length + ' 条记录吗？')) {
        document.getElementById('batchDeleteForm').submit();
    }
}

function openBatchUpdateModal() {
    const selected = document.querySelectorAll('.item-check:checked');
    if (selected.length === 0) {
        alert('请先勾选要修改的台账！');
        return;
    }
    
    const ids = Array.from(selected).map(cb => cb.value).join(',');
    document.getElementById('batch_update_ids').value = ids;
    var myModal = new bootstrap.Modal(document.getElementById('batchUpdateModal'));
    myModal.show();
}

function filterTable() {
    const searchInput = document.getElementById('searchInput').value.toLowerCase();
    const teamFilter = document.getElementById('teamFilter').value;
    const brandFilter = document.getElementById('brandFilter').value;
    const equipFilter = document.getElementById('equipFilter').value;
    const locPrefixFilter = document.getElementById('locPrefixFilter').value;
    
    // 保存筛选状态，方便编辑后不重置
    sessionStorage.setItem('cylSearch', searchInput);
    sessionStorage.setItem('cylTeam', teamFilter);
    sessionStorage.setItem('cylBrand', brandFilter);
    sessionStorage.setItem('cylEquip', equipFilter);
    sessionStorage.setItem('cylLocPrefix', locPrefixFilter);

    const rows = document.querySelectorAll('#cylinderTableBody tr');
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        let team = row.cells.length > 2 ? row.cells[2].textContent.trim() : '';
        let loc = row.cells.length > 3 ? row.cells[3].textContent.trim() : '';
        let equip = row.cells.length > 4 ? row.cells[4].textContent.trim() : '';
        let brand = row.cells.length > 5 ? row.cells[5].textContent.trim() : '';
        
        let locPrefix = loc;
        if(loc.includes('-')) {
            locPrefix = loc.split('-')[0].trim();
        }
        
        let matchSearch = text.includes(searchInput);
        let matchTeam = !teamFilter || team === teamFilter;
        let matchBrand = !brandFilter || brand === brandFilter;
        let matchEquip = !equipFilter || equip === equipFilter;
        let matchLoc = !locPrefixFilter || locPrefix === locPrefixFilter;
        
        if (matchSearch && matchTeam && matchBrand && matchEquip && matchLoc) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

function resetFilters() {
    document.getElementById('searchInput').value = '';
    document.getElementById('teamFilter').value = '';
    document.getElementById('brandFilter').value = '';
    document.getElementById('equipFilter').value = '';
    document.getElementById('locPrefixFilter').value = '';
    sessionStorage.removeItem('cylSearch');
    sessionStorage.removeItem('cylTeam');
    sessionStorage.removeItem('cylBrand');
    sessionStorage.removeItem('cylEquip');
    sessionStorage.removeItem('cylLocPrefix');
    filterTable();
}

document.addEventListener('DOMContentLoaded', function() {
    var editModal = document.getElementById('editModal');
    if (editModal) {
        editModal.addEventListener('show.bs.modal', function (event) {
            var button = event.relatedTarget;
            var id = button.getAttribute('data-cyl-id');
            var loc = button.getAttribute('data-cyl-loc');
            var model = button.getAttribute('data-cyl-model');
            var area = button.getAttribute('data-cyl-area');
            var brand = button.getAttribute('data-cyl-brand');
            var equip = button.getAttribute('data-cyl-equip');
            
            document.getElementById('editForm').action = "/cylinder/edit/" + id;
            if(document.getElementById('edit_location')) document.getElementById('edit_location').value = loc || '';
            if(document.getElementById('edit_model_type')) document.getElementById('edit_model_type').value = model || '';
            if(document.getElementById('edit_area')) document.getElementById('edit_area').value = area || '';
            if(document.getElementById('edit_brand')) document.getElementById('edit_brand').value = brand || '';
            if(document.getElementById('edit_equip')) document.getElementById('edit_equip').value = equip || '';
        });
    }

    const teamSelect = document.getElementById('teamFilter');
    const brandSelect = document.getElementById('brandFilter');
    const equipSelect = document.getElementById('equipFilter');
    const locPrefixSelect = document.getElementById('locPrefixFilter');
    const rows = document.querySelectorAll('#cylinderTableBody tr');
    let teams = new Set();
    let brands = new Set();
    let equips = new Set();
    let locPrefixes = new Set();
    
    rows.forEach(row => {
        if(row.cells.length > 5) {
            let t = row.cells[2].textContent.trim();
            let loc = row.cells[3].textContent.trim();
            let eq = row.cells[4].textContent.trim();
            let b = row.cells[5].textContent.trim();
            
            if(t && t !== '未分配') teams.add(t);
            if(b && b !== '-') brands.add(b);
            if(eq && eq !== '-') equips.add(eq);
            if(loc && loc !== '-') {
                let prefix = loc.includes('-') ? loc.split('-')[0].trim() : loc;
                if(prefix) locPrefixes.add(prefix);
            }
        }
    });
    
    teams.forEach(t => {
        const opt = document.createElement('option');
        opt.value = t; opt.textContent = t;
        if(teamSelect) teamSelect.appendChild(opt);
    });
    brands.forEach(b => {
        const opt = document.createElement('option');
        opt.value = b; opt.textContent = b;
        if(brandSelect) brandSelect.appendChild(opt);
    });
    equips.forEach(eq => {
        const opt = document.createElement('option');
        opt.value = eq; opt.textContent = eq;
        if(equipSelect) equipSelect.appendChild(opt);
    });
    locPrefixes.forEach(lp => {
        const opt = document.createElement('option');
        opt.value = lp; opt.textContent = lp;
        if(locPrefixSelect) locPrefixSelect.appendChild(opt);
    });

    // 恢复之前的筛选状态
    if (sessionStorage.getItem('cylSearch') !== null) {
        if(document.getElementById('searchInput')) document.getElementById('searchInput').value = sessionStorage.getItem('cylSearch');
        if(document.getElementById('teamFilter')) document.getElementById('teamFilter').value = sessionStorage.getItem('cylTeam');
        if(document.getElementById('brandFilter')) document.getElementById('brandFilter').value = sessionStorage.getItem('cylBrand');
        if(document.getElementById('equipFilter')) document.getElementById('equipFilter').value = sessionStorage.getItem('cylEquip');
        if(document.getElementById('locPrefixFilter')) document.getElementById('locPrefixFilter').value = sessionStorage.getItem('cylLocPrefix');
        filterTable();
    }
});
</script>
"""

content = re.sub(script_pattern, new_script.strip(), content, flags=re.DOTALL)

with open(html_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Done")
