import re

def fix(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    text = re.sub(r'btn-info text-white mb-1">.*?(</a|/a|a>)', r'btn-info text-white mb-1">看趋势</a>', text)
    text = re.sub(r'btn-success text-white mb-1">.*?(</a|/a|a>)', r'btn-success text-white mb-1">详情及记录</a>', text)
    
    text = re.sub(r'btn-outline-primary mb-1"[^>]*>.*?/button>', r'btn-outline-primary mb-1" onclick="inspect({{ cyl.id }})" data-bs-toggle="modal" data-bs-target="#inspectModal">填报检查</button>', text)

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(text)

fix('templates/cylinders.html')
fix('templates/tasks.html')
