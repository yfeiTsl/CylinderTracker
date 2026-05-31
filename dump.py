text = open('templates/cylinders.html', encoding='utf-8').read()
import re
m1 = re.search(r'<div class="modal fade" id="addModal".*?</form>', text, re.DOTALL)
m2 = re.search(r'<div class="modal fade" id="editModal".*?</form>', text, re.DOTALL)
print("ADD:")
print(m1.group(0))
print("\nEDIT:")
print(m2.group(0))
