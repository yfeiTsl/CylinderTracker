text = open('templates/cylinders.html.bak', encoding='utf-8').read()
import re
print(re.findall(r'<button.*?编辑.*?</button>', text, re.IGNORECASE))
