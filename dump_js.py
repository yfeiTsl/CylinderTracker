text = open('templates/cylinders.html', encoding='utf-8').read()
x = text.find('<script>')
print(text[x:])
