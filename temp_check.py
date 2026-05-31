import re
text = open('templates/cylinders.html', encoding='utf-8').read()
modals = re.findall(r'<div class="modal fade".*?</form>', text, re.DOTALL)
for m in modals:
    print(m[:100])
    print('Includes area:', 'area' in m)
    print('Includes type=', 'type=' in m)
