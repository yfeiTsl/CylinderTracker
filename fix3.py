import re

with open(r'c:\Users\yfei\Desktop\CylinderTracker\templates\cylinders.html', 'r', encoding='utf-8') as f:
    content = f.read()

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
    const rows = document.querySelectorAll('#cylinderTableBody tr');
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        let team = row.cells.length > 2 ? row.cells[2].textContent.trim() : '';
        let brand = row.cells.length > 5 ? row.cells[5].textContent.trim() : '';
        
        let matchSearch = text.includes(searchInput);
        let matchTeam = !teamFilter || team === teamFilter;
        let matchBrand = !brandFilter || (brand === brandFilter);
        
        if (matchSearch && matchTeam && matchBrand) {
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
    filterTable();
}

document.addEventListener('DOMContentLoaded', function() {
    var editModal = document.getElementById('editModal');
    if (editModal) {
        editModal.addEventListener('show.bs.modal', function (event) {
            var button = event.relatedTarget;
            var id = button.getAttribute('data-cyl-id');
            var code = button.getAttribute('data-cyl-code');
            var loc = button.getAttribute('data-cyl-loc');
            var team = button.getAttribute('data-cyl-team');
            var freq = button.getAttribute('data-cyl-freq');
            var model = button.getAttribute('data-cyl-model');
            var area = button.getAttribute('data-cyl-area');
            var brand = button.getAttribute('data-cyl-brand');
            var equip = button.getAttribute('data-cyl-equip');
            
            document.getElementById('editForm').action = "/cylinder/edit/" + id;
            document.getElementById('edit_code').value = code || '';
            document.getElementById('edit_location').value = loc || '';
            document.getElementById('edit_team').value = team || '';
            document.getElementById('edit_freq').value = freq || 'week';
            document.getElementById('edit_model_type').value = model || '';
            document.getElementById('edit_area').value = area || '';
            document.getElementById('edit_brand').value = brand || '';
            document.getElementById('edit_equip').value = equip || '';
        });
    }

    const teamSelect = document.getElementById('teamFilter');
    const brandSelect = document.getElementById('brandFilter');
    const rows = document.querySelectorAll('#cylinderTableBody tr');
    let teams = new Set();
    let brands = new Set();
    
    rows.forEach(row => {
        if(row.cells.length > 5) {
            let t = row.cells[2].textContent.trim();
            let b = row.cells[5].textContent.trim();
            if(t && t !== '未分配') teams.add(t);
            if(b && b !== '-') brands.add(b);
        }
    });
    
    teams.forEach(t => {
        const opt = document.createElement('option');
        opt.value = t;
        opt.textContent = t;
        if(teamSelect) teamSelect.appendChild(opt);
    });
    
    brands.forEach(b => {
        const opt = document.createElement('option');
        opt.value = b;
        opt.textContent = b;
        if(brandSelect) brandSelect.appendChild(opt);
    });
});
</script>

<div class="modal fade" id="batchUpdateModal" tabindex="-1">
  <div class="modal-dialog">
    <div class="modal-content">
      <form action="{{ url_for('batch_update_cylinders') }}" method="POST">
          <div class="modal-header">
            <h5 class="modal-title">批量修改气缸台账</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
          </div>
          <div class="modal-body">
            <div class="alert alert-warning">注意：只会更新填写了的字段，留空的字段将保持不变。</div>
            <input type="hidden" name="cylinder_ids" id="batch_update_ids">
            <div class="mb-3">
                <label>修改区域</label>
                <input type="text" name="area" class="form-control" placeholder="留空则不修改">
            </div>
            <div class="mb-3">
                <label>修改责任班组</label>
                <input type="text" name="team" class="form-control" placeholder="留空则不修改">
            </div>
            <div class="mb-3">
                <label>修改品牌</label>
                <input type="text" name="brand" class="form-control" placeholder="留空则不修改">
            </div>
            <div class="mb-3">
                <label>修改所属设备</label>
                <input type="text" name="equipment" class="form-control" placeholder="留空则不修改">
            </div>
          </div>
          <div class="modal-footer">
            <button type="submit" class="btn btn-warning text-white fw-bold">确认批量修改</button>
          </div>
      </form>
    </div>
  </div>
</div>
{% endblock %}
"""

pattern = r'<script>.*'
content = re.sub(pattern, new_script, content, flags=re.DOTALL)

with open(r'c:\Users\yfei\Desktop\CylinderTracker\templates\cylinders.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done")
