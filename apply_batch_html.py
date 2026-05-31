import re

with open(r'c:\Users\yfei\Desktop\CylinderTracker\templates\cylinders.html', 'r', encoding='utf-8') as f:
    content = f.read()

batch_update_html = """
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

document.addEventListener('DOMContentLoaded', function() {
    const teamSelect = document.getElementById('teamFilter');
    const brandSelect = document.getElementById('brandFilter');
    let teams = new Set();
    let brands = new Set();
    
    document.querySelectorAll('#cylinderTableBody tr').forEach(row => {
        if(row.cells.length > 5) {
            let t = row.cells[2].textContent.trim();
            let b = row.cells[5].textContent.trim();
            if(t && t !== '未分配') teams.add(t);
            if(b && b !== '-') brands.add(b);
        }
    });
    
    if (teamSelect && brandSelect) {
        teams.forEach(t => {
            let opt = document.createElement('option');
            opt.value = t;
            opt.textContent = t;
            teamSelect.appendChild(opt);
        });
        
        brands.forEach(b => {
            let opt = document.createElement('option');
            opt.value = b;
            opt.textContent = b;
            brandSelect.appendChild(opt);
        });
    }
});
</script>

<!-- Batch Update Modal -->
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
            <button type="submit" class="btn btn-warning">确认批量修改</button>
          </div>
      </form>
    </div>
  </div>
</div>
"""

if "openBatchUpdateModal" not in content:
    content = content.replace('</script>', batch_update_html)
    
with open(r'c:\Users\yfei\Desktop\CylinderTracker\templates\cylinders.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done")
