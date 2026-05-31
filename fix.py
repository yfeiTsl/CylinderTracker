def fix_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # The string we are looking for is exactly: '未分配? }}
    # Which might look like '未分\ufffd? }} or '未分\ufffd }} in python
    # Let's just use regex
    import re
    
    # Fix the missing quote in unassigned replacement
    content = re.sub(r"'未分[^}]*\}\}", r"'未分配' }}", content)
    content = re.sub(r"'未分配[?]\s*\}\}", r"'未分配' }}", content)
    
    # Fix labels
    content = re.sub(r"看趋[^<]*</a>", r"看趋势</a>", content)
    content = re.sub(r"已完[^<]*</span>", r"已完成</span>", content)
    content = re.sub(r"待检[^<]*</span>", r"待检查</span>", content)
    content = re.sub(r"填报检[^<]*</button>", r"填报检查</button>", content)
    
    # Remove weird chars before 天
    content = re.sub(r"[^\w\s}]+天</small>", r"天</small>", content)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

fix_file('templates/cylinders.html')
fix_file('templates/tasks.html')
